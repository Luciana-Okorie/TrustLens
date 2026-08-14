# What's real vs. stubbed, and what's next

This is a working core pipeline, not the full 25-point brief. Here's an
honest breakdown.

## Fully implemented
- Claim extraction + classification (single structured LLM call, schema-
  validated with retry-on-failure)
- pgvector retrieval with a similarity floor
- Evidence-gated evaluation with hallucination rejection (citations checked
  against the actual candidate set)
- Documented, tunable verification scoring (not "ask the LLM for a number")
- Source authority heuristic table
- Full provenance chain (claim → evidence → source, queryable via
  `/claims/:claimId/trace`)
- JWT auth, per-user rate limiting, input length limits, concurrency limits
- Structural + heuristic prompt-injection defense
- Async processing via BullMQ with retries/backoff, SSE progress, polling
  fallback
- Idempotency-key support on verification creation
- Evaluation harness with a small labeled dataset and real metrics
- Unit tests for scoring, source ranking, injection detection, and evaluator
  hallucination-rejection logic
- CI workflow: Python tests, Node tests, dependency audit, docker-compose
  config validation

## Stubbed or simplified (documented, not hidden)
- **Embeddings**: falls back to a deterministic, non-semantic hash-based
  embedding when `OPENAI_API_KEY` isn't set, so the pipeline runs without a
  second API key. Swap in a real embeddings call for actual retrieval
  quality — the interface (`embed(text) -> list[float]`) is already isolated
  in `services/ai-verifier/app/services/embeddings.py`.
- **Evidence corpus**: only the small seed set in
  `evaluation/dataset/corpus.jsonl` (~6 documents). There's no
  crawler/ingestion pipeline for building a real corpus from the open web —
  that's a separate, substantial project on its own.
- **Evaluation dataset size**: the brief calls for 50/20/20/10 claims; the
  starter set here is 12 total, spanning all four categories, to keep it
  reviewable. Expand `evaluation/dataset/claims.jsonl` (and add matching
  corpus entries) to grow it.

## Not built (the brief's stretch goals)
- **RAG strategy comparison** (vector-only vs. vector+keyword vs. hybrid+
  reranking) — the retrieval layer is vector-search-only right now.
- **Human-in-the-loop review dashboard** — no low-confidence review queue,
  reviewer UI, or human/AI verdict comparison storage.
- **OpenTelemetry instrumentation** — spans/metrics named in the brief
  (`verification.duration`, `retrieval.duration`, etc.) aren't wired up.
  Logging exists (`logging` in Python, `console.log`/`console.error` in
  Node) but isn't structured tracing.
- **Playwright end-to-end tests** — not written. `tests/integration/` and
  `tests/e2e/` directories exist as placeholders; see `tests/README.md`.
- **Full CI pipeline** — the workflow runs unit tests, an audit, and a
  compose-config check, but not integration tests, Playwright, or a real
  Docker image build/push.

## Suggested build order from here
1. Wire a real embeddings provider and grow the evidence corpus.
2. Expand the evaluation dataset to the full 50/20/20/10 split and use the
   metrics to tune the scoring weights in `services/ai-verifier/app/services/scoring.py`.
3. Add Playwright covering the login → submit → progress → report flow.
4. Add OpenTelemetry spans around each pipeline stage, and specifically
   track `retrieval.empty_rate` — the brief calls this out as the most
   important operational metric.
5. Human review queue for claims below a confidence threshold.
6. Hybrid retrieval (vector + keyword) and compare against vector-only using
   the same evaluation harness.
