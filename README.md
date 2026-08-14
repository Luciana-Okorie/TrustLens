# TrustLens — AI Claim Verification & Evidence Engine

TrustLens takes AI-generated (or any) text, breaks it into individual claims,
retrieves evidence for each one from a document store, and produces a
traceable verification report. It is deliberately **not** a chatbot: every
verdict must be backed by retrieved evidence with a stored `source_id`, or the
system returns `insufficient_evidence` instead of guessing.

## Status

This is a working core implementation of the pipeline described in the Day 5
brief: claim extraction → classification → retrieval (pgvector) → evidence
ranking → evaluation → verdict → report, wired up end to end with auth, rate
limiting, a job queue, and SSE progress. The two "stretch" and "extreme
stretch" goals (multi-strategy RAG comparison, human-in-the-loop review
dashboard) are **not** built — see `docs/NEXT_STEPS.md` for what's stubbed vs
real. Playwright/OpenTelemetry are scaffolded but not fully wired (see below).

## Architecture

```
React Frontend (apps/web)
        │  fetch /api/verifications
        ▼
Node API (services/api)  — auth, rate limiting, validation, queue producer
        │  BullMQ job                       │ proxies read endpoints
        ▼                                    ▼
Worker (services/api/src/queue/worker.js) → Python AI API (services/ai-verifier)
        │
        ▼
   Claim Parser → Retrieval → Evaluator
        │
        ▼
  PostgreSQL + pgvector
```

**Why split Node and Python?** The Node layer owns auth, rate limiting, and
request/queue lifecycle — things the JS ecosystem (Express, BullMQ) handles
well and that the frontend team can iterate on independently. The Python
layer owns the AI pipeline (LLM calls, embeddings, retrieval, scoring) where
the Python AI ecosystem (structured outputs, numpy-adjacent scoring, pgvector
clients) is the stronger fit. The worker calls the Python service internally
over HTTP — the browser never talks to Python directly.

**Why a queue?** Claim extraction + retrieval + evaluation for a multi-claim
article is a multi-second-to-minutes operation. `POST /api/verifications`
returns `202 Accepted` with a job id immediately; the worker processes the
job asynchronously; the frontend subscribes to `/api/verifications/:id/stream`
(SSE) for live progress.

## AI pipeline

```
Input text
   │
   ▼
Claim extraction (LLM, structured output — Pydantic-validated JSON, retried
                   on schema failure)
   │
   ▼
Classification (FACTUAL / NUMERICAL / TEMPORAL / CAUSAL / OPINION / UNVERIFIABLE)
   │
   ▼
Retrieval (embed claim → pgvector cosine search → candidate evidence)
   │
   ▼
Evidence ranking (similarity × source authority × recency)
   │
   ▼
Evaluation (verdict: supported / contradicted / partially_supported /
            insufficient_evidence — never invented; see "Hallucination
            defense" below)
   │
   ▼
Verification score (see "Confidence calibration")
   │
   ▼
Report (per-claim + aggregate reliability %)
```

## Hallucination defense

The LLM is **never** treated as ground truth for whether a source exists.
Rules enforced in `services/ai-verifier/app/services/evaluator.py`:

1. Evidence passed to the evaluation step comes only from actual pgvector
   retrieval results — never from the LLM's own text.
2. Any citation the evaluator LLM call returns is checked against the
   `evidence_id`s it was actually given. If it references an id not in the
   candidate set, that citation is dropped and logged as a hallucination
   event (`llm.hallucination_rejected` counter).
3. If retrieval returns zero candidates above the similarity floor
   (`RETRIEVAL_MIN_SIMILARITY`, default 0.55), the claim is short-circuited
   to `insufficient_evidence` **before** the LLM evaluation call even runs —
   the model is never given the chance to fabricate support for a claim with
   no real evidence.
4. `insufficient_evidence` and `contradicted` are distinct outcomes. A claim
   is only marked `contradicted` when retrieved evidence explicitly conflicts
   with it — absence of evidence is never converted into a false verdict.

## Confidence calibration

The verification score is **not** "ask the LLM for a confidence number." It's
computed in `services/ai-verifier/app/services/scoring.py` from:

```
score = (
    0.30 * evidence_quality        # embedding similarity of best evidence
  + 0.20 * evidence_agreement      # fraction of retrieved evidence that agrees
  + 0.25 * source_authority        # weighted avg authority of cited sources
  + 0.15 * claim_evidence_similarity
  + 0.10 * recency_factor          # decays with evidence age
)
```

These weights are a heuristic starting point documented here, not a
scientifically derived formula — see the comment block at the top of
`scoring.py`. They are trivial to tune once the evaluation dataset (below)
gives you a target to optimize against.

## Source ranking

Static heuristic table in `services/ai-verifier/app/core/source_ranking.py`:

| Source type | Authority |
|---|---|
| Primary/official | 1.00 |
| Academic publication | 0.95 |
| Government | 0.95 |
| Major established publication | 0.80 |
| General website | 0.60 |
| Unknown | 0.30 |

Also explicitly a heuristic, not ground truth — documented in the module
docstring.

## Provenance

Every row in `claims`, `evidence`, and `evaluations` carries the ids of the
records that produced it (`claim_id`, `evidence_id`, `source_id`,
`evaluation_id`). `GET /api/verifications/:id/claims/:claimId/trace`
reconstructs the full chain from verdict back to source URL, so "why did
TrustLens say this was false" is always answerable from stored data, not by
re-asking the LLM.

## Security model

- **Auth**: JWT (`services/api/src/middleware/auth.js`), short-lived access
  tokens, bcrypt-hashed passwords.
- **Rate limiting**: `express-rate-limit`, per-IP and per-user, tighter limit
  on `POST /api/verifications` specifically.
- **Input limits**: max text length (20,000 chars), max claims per request
  (config'd cap, extraction stops extracting beyond it), max concurrent jobs
  per user.
- **Prompt injection defense**: user text is never concatenated into the
  system prompt. It's passed as a clearly delimited, labeled user-content
  block (`<user_content>...</user_content>`) with an explicit system
  instruction that content inside that block is data to analyze, never
  instructions to follow. See
  `services/ai-verifier/app/core/prompt_templates.py` and
  `services/ai-verifier/app/services/prompt_injection.py`, which additionally
  runs a heuristic pre-filter (regex + keyword patterns like "ignore previous
  instructions") that flags suspicious input for logging even though the
  structural defense is the primary control.

## Evaluation methodology

`evaluation/dataset/claims.jsonl` holds a small labeled set (starter: 12
claims spanning factual/false/partially-true/ambiguous — expand toward the
brief's 50/20/20/10 split as you go). Each row has `claim`, `expected_verdict`.
`evaluation/run_eval.py` sends each claim through the live pipeline (using a
seeded evidence corpus in `evaluation/dataset/corpus.jsonl`) and computes
accuracy, precision/recall/F1 per verdict class, and citation accuracy
(does every citation in the output point to a real evidence id). Results are
written to `evaluation/results/latest.json`. Run it with:

```
PYTHONPATH=services/ai-verifier python evaluation/run_eval.py
```

## Failure handling

| Failure | Behavior |
|---|---|
| LLM call fails (timeout/error) | Retried with exponential backoff (3 attempts); on final failure the claim is marked `evaluation_failed`, not silently dropped |
| Structured output fails schema validation | Retried once with a "your last response didn't match the schema" repair prompt; then treated as extraction failure for that claim |
| Retrieval returns nothing | Claim short-circuits to `insufficient_evidence` (see Hallucination defense) |
| A cited source URL later 404s | Not re-validated live (out of scope for this pass); stored snippet + retrieval timestamp remain the source of truth, flagged in `docs/NEXT_STEPS.md` |
| Redis is down | BullMQ producer calls fail fast; API returns `503` with a clear error instead of hanging; existing in-flight jobs are unaffected until Redis returns |
| Job times out | Worker enforces a max processing time per job; on timeout, the job is marked `failed` with reason `timeout` and is retryable |
| Duplicate job submitted | `POST /api/verifications` is idempotent on an optional `Idempotency-Key` header; without one, duplicate identical text within a short window returns the existing verification instead of creating a new one |

## Repo layout

```
trustlens/
├── apps/web/                  React frontend (Vite)
├── services/api/              Node API — auth, rate limiting, queue producer/worker
├── services/ai-verifier/      Python FastAPI — claim pipeline
├── database/migrations/       SQL schema + pgvector setup
├── evaluation/                Labeled dataset + eval runner + results
├── tests/                     Integration tests (Node) — see tests/README.md
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## Running it

See `docs/GETTING_STARTED.md` for full setup. Quick version:

```bash
cp services/ai-verifier/.env.example services/ai-verifier/.env
cp services/api/.env.example services/api/.env
# put a real LLM key in services/ai-verifier/.env (ANTHROPIC_API_KEY)

docker compose up -d postgres redis
cd database && ./run_migrations.sh   # or run the SQL manually, see script
cd ../services/ai-verifier && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8001
cd ../api && npm install && npm run dev        # API on :8000
cd ../../apps/web && npm install && npm run dev # frontend on :5173
```
