import { Router } from "express";
import { QueueEvents } from "bullmq";
import { z } from "zod";
import { pool } from "../db.js";
import { connection } from "../redis.js";
import { verificationQueue, VERIFICATION_QUEUE_NAME } from "../queue/queue.js";
import { verifyLimiter } from "../middleware/rateLimit.js";

export const verificationsRouter = Router();

const MAX_TEXT_LENGTH = Number(process.env.MAX_TEXT_LENGTH || 20_000);
const MAX_CONCURRENT_JOBS_PER_USER = Number(process.env.MAX_CONCURRENT_JOBS_PER_USER || 3);

const createSchema = z.object({
  text: z.string().min(1).max(MAX_TEXT_LENGTH),
});

const queueEvents = new QueueEvents(VERIFICATION_QUEUE_NAME, { connection });

// ─────────────────────────────────────────────────────────────
// POST /api/verifications  — create + enqueue (202 Accepted)
// ─────────────────────────────────────────────────────────────
verificationsRouter.post("/", verifyLimiter, async (req, res) => {
  const parsed = createSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: parsed.error.flatten() });
  }
  const { text } = parsed.data;
  const idempotencyKey = req.header("Idempotency-Key") || null;
  const userId = req.user.id;

  // Idempotency: if this user already submitted this exact key, return the
  // existing verification instead of creating a duplicate job.
  if (idempotencyKey) {
    const existing = await pool.query(
      "SELECT id, status FROM verifications WHERE user_id = $1 AND idempotency_key = $2",
      [userId, idempotencyKey]
    );
    if (existing.rowCount > 0) {
      return res.status(202).json({
        verificationId: existing.rows[0].id,
        status: existing.rows[0].status,
        deduplicated: true,
      });
    }
  }

  // Concurrency limit: prevent one user from flooding the queue.
  const activeCount = await pool.query(
    `SELECT count(*) FROM verifications
     WHERE user_id = $1 AND status IN ('pending', 'processing')`,
    [userId]
  );
  if (Number(activeCount.rows[0].count) >= MAX_CONCURRENT_JOBS_PER_USER) {
    return res.status(429).json({
      error: `Max ${MAX_CONCURRENT_JOBS_PER_USER} concurrent verifications per user. Wait for one to finish.`,
    });
  }

  const verificationResult = await pool.query(
    `INSERT INTO verifications (user_id, input_text, status, idempotency_key)
     VALUES ($1, $2, 'pending', $3) RETURNING id`,
    [userId, text, idempotencyKey]
  );
  const verificationId = verificationResult.rows[0].id;

  let job;
  try {
    job = await verificationQueue.add(
      "verify",
      { verificationId, text },
      { jobId: verificationId }
    );
  } catch (err) {
    // Redis/queue unavailable — fail fast with a clear error rather than
    // leaving the client hanging.
    return res.status(503).json({ error: "Verification queue unavailable, try again shortly." });
  }

  await pool.query(
    `INSERT INTO verification_jobs (verification_id, queue_job_id, status)
     VALUES ($1, $2, 'queued')`,
    [verificationId, job.id]
  );

  return res.status(202).json({ verificationId, status: "pending" });
});

// ─────────────────────────────────────────────────────────────
// GET /api/verifications/:id — status + report once completed
// ─────────────────────────────────────────────────────────────
verificationsRouter.get("/:id", async (req, res) => {
  const { id } = req.params;
  const result = await pool.query(
    `SELECT id, status, overall_reliability, created_at, completed_at
     FROM verifications WHERE id = $1 AND user_id = $2`,
    [id, req.user.id]
  );
  if (result.rowCount === 0) return res.status(404).json({ error: "Not found" });
  return res.json(result.rows[0]);
});

// ─────────────────────────────────────────────────────────────
// GET /api/verifications/:id/claims — full claim list with evidence + verdicts
// ─────────────────────────────────────────────────────────────
verificationsRouter.get("/:id/claims", async (req, res) => {
  const { id } = req.params;

  const owns = await pool.query("SELECT id FROM verifications WHERE id = $1 AND user_id = $2", [
    id,
    req.user.id,
  ]);
  if (owns.rowCount === 0) return res.status(404).json({ error: "Not found" });

  const claims = await pool.query(
    `SELECT c.id, c.claim_index, c.text, c.category,
            e.verdict, e.confidence, e.verification_score, e.reasoning
     FROM claims c
     LEFT JOIN evaluations e ON e.claim_id = c.id
     WHERE c.verification_id = $1
     ORDER BY c.claim_index ASC`,
    [id]
  );
  return res.json({ claims: claims.rows });
});

// ─────────────────────────────────────────────────────────────
// GET /api/verifications/:id/claims/:claimId/trace — full provenance chain
// ─────────────────────────────────────────────────────────────
verificationsRouter.get("/:id/claims/:claimId/trace", async (req, res) => {
  const { id, claimId } = req.params;

  const claim = await pool.query(
    `SELECT c.* FROM claims c
     JOIN verifications v ON v.id = c.verification_id
     WHERE c.id = $1 AND c.verification_id = $2 AND v.user_id = $3`,
    [claimId, id, req.user.id]
  );
  if (claim.rowCount === 0) return res.status(404).json({ error: "Not found" });

  const evaluation = await pool.query("SELECT * FROM evaluations WHERE claim_id = $1", [claimId]);
  const evidence = await pool.query(
    `SELECT ev.id AS evidence_id, ev.similarity_score, ev.rank,
            ed.title, ed.text_snippet, ed.published_at, ed.retrieved_at,
            s.id AS source_id, s.name AS source_name, s.source_type, s.url
     FROM evidence ev
     JOIN evidence_documents ed ON ed.id = ev.evidence_document_id
     JOIN sources s ON s.id = ed.source_id
     WHERE ev.claim_id = $1
     ORDER BY ev.rank ASC`,
    [claimId]
  );

  return res.json({
    claim: claim.rows[0],
    evaluation: evaluation.rows[0] || null,
    evidence: evidence.rows,
  });
});

// ─────────────────────────────────────────────────────────────
// GET /api/verifications/:id/stream — SSE progress updates
// ─────────────────────────────────────────────────────────────
verificationsRouter.get("/:id/stream", async (req, res) => {
  const { id } = req.params;

  const owns = await pool.query("SELECT id, status FROM verifications WHERE id = $1 AND user_id = $2", [
    id,
    req.user.id,
  ]);
  if (owns.rowCount === 0) return res.status(404).json({ error: "Not found" });

  res.writeHead(200, {
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache",
    Connection: "keep-alive",
  });

  const send = (event, data) => {
    res.write(`event: ${event}\n`);
    res.write(`data: ${JSON.stringify(data)}\n\n`);
  };

  send("status", { status: owns.rows[0].status });

  if (owns.rows[0].status === "completed" || owns.rows[0].status === "failed") {
    send("done", { status: owns.rows[0].status });
    return res.end();
  }

  const onProgress = ({ jobId, data }) => {
    if (jobId === id) send("progress", data);
  };
  const onCompleted = ({ jobId }) => {
    if (jobId === id) {
      send("done", { status: "completed" });
      cleanup();
      res.end();
    }
  };
  const onFailed = ({ jobId, failedReason }) => {
    if (jobId === id) {
      send("done", { status: "failed", reason: failedReason });
      cleanup();
      res.end();
    }
  };

  queueEvents.on("progress", onProgress);
  queueEvents.on("completed", onCompleted);
  queueEvents.on("failed", onFailed);

  function cleanup() {
    queueEvents.off("progress", onProgress);
    queueEvents.off("completed", onCompleted);
    queueEvents.off("failed", onFailed);
  }

  req.on("close", cleanup);
});
