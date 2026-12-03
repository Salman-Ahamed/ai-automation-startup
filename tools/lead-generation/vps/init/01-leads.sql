-- Runs once, the first time the Postgres container starts with an empty volume.
-- Creates a separate "leads" database next to n8n's own database.

CREATE DATABASE leads;

\connect leads

CREATE TABLE IF NOT EXISTS leads (
    page_id             TEXT PRIMARY KEY,
    page_name           TEXT,
    page_url            TEXT,
    category            TEXT,
    followers           INTEGER,
    phone               TEXT,           -- E.164, validated by the collector
    email               TEXT,
    website             TEXT,
    intro               TEXT,
    active_ads          INTEGER,
    max_running_days    INTEGER,
    message_cta         BOOLEAN,
    sample_ad_text      TEXT,
    keyword             TEXT,
    hard_filter_passed  BOOLEAN,
    hard_filter_reason  TEXT,
    rule_score          INTEGER,
    ai_niche            TEXT,
    ai_is_seller        BOOLEAN,
    ai_suspicious       BOOLEAN,
    ai_reason           TEXT,
    auto_status         TEXT,           -- written by n8n only
    status              TEXT NOT NULL DEFAULT 'New Lead',   -- edited by people
    human_relevant      BOOLEAN,        -- filled in during the human check
    notes               TEXT,
    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS do_not_contact (
    page_id     TEXT PRIMARY KEY,
    reason      TEXT,
    added_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS leads_status_idx ON leads (status);
CREATE INDEX IF NOT EXISTS leads_score_idx ON leads (rule_score);

-- Keeps human work and automation apart:
--  * n8n writes only auto_status. People edit status (for example in NocoDB).
--  * A new auto_status is copied into status only while the lead is still in an
--    automatic stage, so n8n can never undo 'Contacted', 'Replied', etc.
--  * Pages on the do-not-contact list are always marked 'Do Not Contact'.
CREATE OR REPLACE FUNCTION protect_lead_status() RETURNS trigger AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM do_not_contact d WHERE d.page_id = NEW.page_id) THEN
        NEW.status := 'Do Not Contact';
    ELSIF NEW.auto_status IS NOT NULL AND (
            TG_OP = 'INSERT'
            OR (NEW.auto_status IS DISTINCT FROM OLD.auto_status
                AND OLD.status IN ('New Lead', 'Researching', 'Low Priority', 'Qualified', 'Disqualified'))
          ) THEN
        NEW.status := NEW.auto_status;
    END IF;
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS leads_protect_status ON leads;
CREATE TRIGGER leads_protect_status
    BEFORE INSERT OR UPDATE ON leads
    FOR EACH ROW EXECUTE FUNCTION protect_lead_status();
