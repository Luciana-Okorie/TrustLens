# Getting Started

## Prerequisites

- Docker (for Postgres + Redis)
- Python 3.12+
- Node.js 20+
- An Anthropic API key (for claim extraction/classification/evaluation)
- Optional: an OpenAI API key for real embeddings — without one, retrieval
  uses a deterministic local fallback embedding (fine for getting the
  pipeline running end to end, but not semantically meaningful — see
  `services/ai-verifier/app/services/embeddings.py`)

## 1. Start infrastructure

```bash
docker compose up -d postgres redis
```

## 2. Set up the database

```bash
cd database
./run_migrations.sh
cd ..
```

(Requires `psql` on your PATH. If you don't have it, run the SQL in
`database/migrations/001_init.sql` manually against the `trustlens` database
using any Postgres client — DBeaver, TablePlus, `docker exec -it
trustlens-postgres psql -U trustlens`, etc.)

## 3. Configure environment variables

```bash
cp services/ai-verifier/.env.example services/ai-verifier/.env
cp services/api/.env.example services/api/.env
cp apps/web/.env.example apps/web/.env
```

Edit `services/ai-verifier/.env` and set `ANTHROPIC_API_KEY`. Make sure
`INTERNAL_SERVICE_TOKEN` matches between `services/ai-verifier/.env` and
`services/api/.env` (they're pre-filled with the same dev default —
change both together if you change either).

## 4. Install and run the Python AI service

```bash
cd services/ai-verifier
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

## 5. Install and run the Node API + worker (two terminals)

```bash
cd services/api
npm install
npm run dev      # terminal 1: HTTP API on :8000
npm run worker    # terminal 2: BullMQ worker that calls the Python service
```

## 6. Install and run the frontend

```bash
cd apps/web
npm install
npm run dev       # http://localhost:5173
```

## 7. Try it

Open http://localhost:5173, sign up with any email/password (min 8 chars),
and paste some text, e.g.:

> The World Wide Web was invented in 1995 by Google. The Earth has one moon.
> Vaccines cause autism in children.

Note: without seeding `evidence_documents` with reference material, retrieval
will return nothing and every claim will come back `insufficient_evidence` —
that's the hallucination guard working as intended, not a bug. To see real
verdicts, run the evaluation seed script, which populates a small evidence
corpus:

```bash
PYTHONPATH=services/ai-verifier python evaluation/run_eval.py
```

That truncates and reseeds `sources`/`evidence_documents` with the corpus in
`evaluation/dataset/corpus.jsonl` and also runs the labeled eval set, printing
accuracy/precision/recall/F1 to the console and to
`evaluation/results/latest.json`. After running it, submit one of the claims
from `evaluation/dataset/claims.jsonl` through the UI to see a real evidence-
backed verdict.

## Running tests

```bash
# Python unit tests
cd services/ai-verifier && pytest -v

# Node tests
cd services/api && npm test
```
