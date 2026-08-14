-- TrustLens initial schema
-- Run against a database that has the pgvector extension available
-- (the ankane/pgvector docker image already includes it).

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "pgcrypto"; -- for gen_random_uuid()

-- ─────────────────────────────────────────────────────────────
-- users
-- ─────────────────────────────────────────────────────────────
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- sources — a publication/site/document origin
-- ─────────────────────────────────────────────────────────────
CREATE TABLE sources (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    url             TEXT,
    source_type     TEXT NOT NULL CHECK (
                        source_type IN (
                            'primary', 'academic', 'government',
                            'major_publication', 'general_website', 'unknown'
                        )
                    ),
    authority_score NUMERIC(3,2) NOT NULL DEFAULT 0.30,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- evidence_documents — chunked, embedded reference material used
-- for retrieval. This is the corpus TrustLens searches against.
-- ─────────────────────────────────────────────────────────────
CREATE TABLE evidence_documents (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id         UUID NOT NULL REFERENCES sources(id),
    title             TEXT,
    text_snippet      TEXT NOT NULL,
    published_at      DATE,
    retrieved_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    embedding         VECTOR(1536),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX evidence_documents_embedding_idx
    ON evidence_documents
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- ─────────────────────────────────────────────────────────────
-- verifications — one per submitted text
-- ─────────────────────────────────────────────────────────────
CREATE TABLE verifications (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID REFERENCES users(id),
    input_text          TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pending' CHECK (
                            status IN ('pending', 'processing', 'completed', 'failed')
                        ),
    overall_reliability NUMERIC(5,2),
    idempotency_key     TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at        TIMESTAMPTZ
);

CREATE UNIQUE INDEX verifications_idempotency_key_idx
    ON verifications(user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

-- ─────────────────────────────────────────────────────────────
-- verification_jobs — queue/worker bookkeeping
-- ─────────────────────────────────────────────────────────────
CREATE TABLE verification_jobs (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_id   UUID NOT NULL REFERENCES verifications(id),
    queue_job_id      TEXT,
    status            TEXT NOT NULL DEFAULT 'queued' CHECK (
                          status IN ('queued', 'active', 'completed', 'failed', 'timeout')
                      ),
    attempts          INT NOT NULL DEFAULT 0,
    error              TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- claims — extracted from a verification's input text
-- ─────────────────────────────────────────────────────────────
CREATE TABLE claims (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_id   UUID NOT NULL REFERENCES verifications(id),
    claim_index       INT NOT NULL,
    text              TEXT NOT NULL,
    category          TEXT NOT NULL CHECK (
                          category IN (
                              'FACTUAL', 'NUMERICAL', 'TEMPORAL',
                              'CAUSAL', 'OPINION', 'UNVERIFIABLE'
                          )
                      ),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- evidence — evidence_documents retrieved+ranked for a specific claim
-- ─────────────────────────────────────────────────────────────
CREATE TABLE evidence (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id              UUID NOT NULL REFERENCES claims(id),
    evidence_document_id  UUID NOT NULL REFERENCES evidence_documents(id),
    similarity_score      NUMERIC(5,4) NOT NULL,
    rank                  INT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- evaluations — the verdict for a claim, with full provenance
-- ─────────────────────────────────────────────────────────────
CREATE TABLE evaluations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id            UUID NOT NULL REFERENCES claims(id),
    verdict             TEXT NOT NULL CHECK (
                            verdict IN (
                                'supported', 'contradicted',
                                'partially_supported', 'insufficient_evidence',
                                'evaluation_failed'
                            )
                        ),
    confidence          NUMERIC(5,4) NOT NULL,
    verification_score  NUMERIC(5,4) NOT NULL,
    reasoning           TEXT,
    cited_evidence_ids  UUID[] NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX claims_verification_id_idx ON claims(verification_id);
CREATE INDEX evidence_claim_id_idx ON evidence(claim_id);
CREATE INDEX evaluations_claim_id_idx ON evaluations(claim_id);
CREATE INDEX verification_jobs_verification_id_idx ON verification_jobs(verification_id);
