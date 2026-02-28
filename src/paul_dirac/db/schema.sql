-- Paul Dirac schema — arXiv paper discovery agent
-- Run once on startup via init_schema()

-- Base tables (original schema for fresh installs)
CREATE TABLE IF NOT EXISTS topics (
    id              SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    arxiv_categories TEXT[] NOT NULL DEFAULT '{}',
    keywords        TEXT[] NOT NULL DEFAULT '{}',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS papers (
    id                SERIAL PRIMARY KEY,
    arxiv_id          TEXT NOT NULL UNIQUE,
    title             TEXT NOT NULL,
    authors           JSONB NOT NULL DEFAULT '[]',
    abstract          TEXT NOT NULL DEFAULT '',
    primary_category  TEXT NOT NULL DEFAULT '',
    categories        TEXT[] NOT NULL DEFAULT '{}',
    published_date    TIMESTAMPTZ,
    updated_date      TIMESTAMPTZ,
    pdf_url           TEXT NOT NULL DEFAULT '',
    abs_url           TEXT NOT NULL DEFAULT '',
    doi               TEXT,
    journal_ref       TEXT,
    comment           TEXT,
    relevance_summary TEXT NOT NULL DEFAULT '',
    relevance_score   FLOAT NOT NULL DEFAULT 0.0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS paper_topics (
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    PRIMARY KEY (paper_id, topic_id)
);

-- Migrations for existing databases (safe to re-run, must run BEFORE indexes that reference new columns)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'papers' AND column_name = 'is_read') THEN
        ALTER TABLE papers ADD COLUMN is_read BOOLEAN NOT NULL DEFAULT FALSE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'papers' AND column_name = 'read_at') THEN
        ALTER TABLE papers ADD COLUMN read_at TIMESTAMPTZ;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'papers' AND column_name = 'notes') THEN
        ALTER TABLE papers ADD COLUMN notes TEXT;
    END IF;
END $$;

-- Indexes for common queries (after migrations so new columns exist)
CREATE INDEX IF NOT EXISTS idx_papers_arxiv_id ON papers(arxiv_id);
CREATE INDEX IF NOT EXISTS idx_papers_published_date ON papers(published_date);
CREATE INDEX IF NOT EXISTS idx_papers_primary_category ON papers(primary_category);
CREATE INDEX IF NOT EXISTS idx_papers_relevance_score ON papers(relevance_score);
CREATE INDEX IF NOT EXISTS idx_topics_is_active ON topics(is_active);
CREATE INDEX IF NOT EXISTS idx_papers_is_read ON papers(is_read);
