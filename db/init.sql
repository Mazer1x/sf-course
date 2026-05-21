-- ═══════════════════════════════════════════════════════════════
--  Automatoria — Database Init Script
--  Drops ALL old tables, creates 7 new tables from scratch.
-- ═══════════════════════════════════════════════════════════════

-- Drop old tables (children first due to FK constraints)
DROP TABLE IF EXISTS edit_requests   CASCADE;
DROP TABLE IF EXISTS domains         CASCADE;
DROP TABLE IF EXISTS generated_sites CASCADE;
DROP TABLE IF EXISTS payments        CASCADE;
DROP TABLE IF EXISTS answers         CASCADE;
DROP TABLE IF EXISTS survey_sessions CASCADE;
DROP TABLE IF EXISTS survey_sessions_api CASCADE;
DROP TABLE IF EXISTS users           CASCADE;

-- ════════════════════════════════════════
-- 1. USERS
-- ════════════════════════════════════════
CREATE TABLE users (
    id              SERIAL PRIMARY KEY,
    telegram_id     BIGINT UNIQUE,
    source          VARCHAR(16) NOT NULL DEFAULT 'telegram',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ════════════════════════════════════════
-- 2. SURVEY_SESSIONS
-- ════════════════════════════════════════
CREATE TABLE survey_sessions (
    id              VARCHAR(64) PRIMARY KEY,
    user_id         INT REFERENCES users(id) ON DELETE SET NULL,
    source          VARCHAR(16) NOT NULL DEFAULT 'web',
    telegram_id     BIGINT,
    status          VARCHAR(16) NOT NULL DEFAULT 'in_progress',
    current_stage   VARCHAR(16) NOT NULL DEFAULT 'strategy',
    current_state   VARCHAR(64) NOT NULL DEFAULT 'welcome',
    selected_variant SMALLINT,
    return_to_summary VARCHAR(64),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    flushed_at      TIMESTAMPTZ
);

CREATE INDEX idx_sessions_user       ON survey_sessions(user_id);
CREATE INDEX idx_sessions_telegram   ON survey_sessions(telegram_id);
CREATE INDEX idx_sessions_status     ON survey_sessions(status);
CREATE INDEX idx_sessions_updated    ON survey_sessions(updated_at DESC);

-- ════════════════════════════════════════
-- 3. ANSWERS (one row per question — for analytics)
-- ════════════════════════════════════════
CREATE TABLE answers (
    id              SERIAL PRIMARY KEY,
    session_id      VARCHAR(64) NOT NULL REFERENCES survey_sessions(id) ON DELETE CASCADE,
    stage           VARCHAR(16) NOT NULL DEFAULT 'other',
    question_key    VARCHAR(64) NOT NULL,
    answer_value    TEXT,
    answer_type     VARCHAR(16) NOT NULL DEFAULT 'text',
    is_skipped      BOOLEAN NOT NULL DEFAULT FALSE,
    answered_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE(session_id, question_key)
);

CREATE INDEX idx_answers_session     ON answers(session_id);
CREATE INDEX idx_answers_key         ON answers(question_key);
CREATE INDEX idx_answers_stage       ON answers(stage);

-- ════════════════════════════════════════
-- 4. GENERATED_SITES (3 variants per session)
-- ════════════════════════════════════════
CREATE TABLE generated_sites (
    id              SERIAL PRIMARY KEY,
    session_id      VARCHAR(64) NOT NULL REFERENCES survey_sessions(id) ON DELETE CASCADE,
    variant_number  SMALLINT NOT NULL CHECK (variant_number BETWEEN 1 AND 3),
    preview_hash    VARCHAR(32) NOT NULL UNIQUE,
    preview_url     TEXT GENERATED ALWAYS AS ('https://automatoria.ru/' || preview_hash) STORED,
    is_selected     BOOLEAN NOT NULL DEFAULT FALSE,
    generator_input JSONB,
    generator_response JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE(session_id, variant_number)
);

CREATE INDEX idx_sites_session       ON generated_sites(session_id);

-- ════════════════════════════════════════
-- 5. DOMAINS (preview hash → production domain)
-- ════════════════════════════════════════
CREATE TABLE domains (
    id              SERIAL PRIMARY KEY,
    session_id      VARCHAR(64) NOT NULL REFERENCES survey_sessions(id) ON DELETE CASCADE,
    site_id         INT REFERENCES generated_sites(id) ON DELETE SET NULL,
    domain_name     VARCHAR(255) NOT NULL,
    domain_type     VARCHAR(16) NOT NULL DEFAULT 'preview',
    status          VARCHAR(16) NOT NULL DEFAULT 'suggested',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    activated_at    TIMESTAMPTZ
);

CREATE INDEX idx_domains_session     ON domains(session_id);
CREATE INDEX idx_domains_name        ON domains(domain_name);

-- ════════════════════════════════════════
-- 6. EDIT_REQUESTS (up to 5 iterations)
-- ════════════════════════════════════════
CREATE TABLE edit_requests (
    id              SERIAL PRIMARY KEY,
    site_id         INT NOT NULL REFERENCES generated_sites(id) ON DELETE CASCADE,
    iteration       SMALLINT NOT NULL,
    edit_type       VARCHAR(32),
    description     TEXT NOT NULL,
    applied_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_edits_site          ON edit_requests(site_id);

-- ════════════════════════════════════════
-- 7. PAYMENTS
-- ════════════════════════════════════════
CREATE TABLE payments (
    id              SERIAL PRIMARY KEY,
    session_id      VARCHAR(64) NOT NULL REFERENCES survey_sessions(id) ON DELETE CASCADE,
    amount          NUMERIC(10,2) NOT NULL,
    currency        VARCHAR(3) NOT NULL DEFAULT 'RUB',
    status          VARCHAR(16) NOT NULL DEFAULT 'pending',
    method          VARCHAR(16),
    promo_code      VARCHAR(32),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ
);

CREATE INDEX idx_payments_session    ON payments(session_id);
CREATE INDEX idx_payments_status     ON payments(status);
