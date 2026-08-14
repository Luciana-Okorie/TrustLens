import "dotenv/config";
import { Worker } from "bullmq";
import { connection } from "../redis.js";
import { pool } from "../db.js";
import { VERIFICATION_QUEUE_NAME } from "./queue.js";

const AI_VERIFIER_URL = process.env.AI_VERIFIER_URL || "http://localhost:8001";
const INTERNAL_SERVICE_TOKEN = process.env.INTERNAL_SERVICE_TOKEN || "";
const JOB_TIMEOUT_MS = Number(process.env.JOB_TIMEOUT_MS || 120_000);

async function withTimeout(promise, ms, onTimeoutMessage) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(onTimeoutMessage)), ms);
  });
  try {
    return await Promise.race([promise, timeout]);
  } finally {
    clearTimeout(timer);
  }
}

async function processVerification(job) {
  const { verificationId, text } = job.data;

  await job.updateProgress({ stage: "extracting_claims", percent: 10 });
  await pool.query("UPDATE verifications SET status = 'processing' WHERE id = $1", [verificationId]);
  await pool.query(
    "UPDATE verification_jobs SET status = 'active', attempts = attempts + 1, updated_at = now() WHERE verification_id = $1",
    [verificationId]
  );

  try {
    const response = await withTimeout(
      fetch(`${AI_VERIFIER_URL}/verify`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-internal-token": INTERNAL_SERVICE_TOKEN,
        },
        body: JSON.stringify({ verification_id: verificationId, text }),
      }),
      JOB_TIMEOUT_MS,
      "Verification job timed out"
    );

    await job.updateProgress({ stage: "evaluating_claims", percent: 70 });

    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`AI verifier returned ${response.status}: ${detail}`);
    }

    const result = await response.json();

    await job.updateProgress({ stage: "building_report", percent: 95 });

    await pool.query(
      "UPDATE verification_jobs SET status = 'completed', updated_at = now() WHERE verification_id = $1",
      [verificationId]
    );

    await job.updateProgress({ stage: "completed", percent: 100 });
    return result;
  } catch (err) {
    const isTimeout = err.message.includes("timed out");
    await pool.query(
      "UPDATE verification_jobs SET status = $2, error = $3, updated_at = now() WHERE verification_id = $1",
      [verificationId, isTimeout ? "timeout" : "failed", err.message]
    );
    await pool.query("UPDATE verifications SET status = 'failed' WHERE id = $1", [verificationId]);
    throw err; // let BullMQ apply its retry/backoff policy
  }
}

const worker = new Worker(VERIFICATION_QUEUE_NAME, processVerification, {
  connection,
  concurrency: 5,
});

worker.on("completed", (job) => {
  console.log(`[worker] job ${job.id} completed for verification ${job.data.verificationId}`);
});

worker.on("failed", (job, err) => {
  console.error(`[worker] job ${job?.id} failed:`, err.message);
});

console.log("[worker] TrustLens verification worker started");
