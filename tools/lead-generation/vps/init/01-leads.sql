-- Runs once, the first time the container starts with an empty data volume,
-- inside the "leads" database (POSTGRES_DB).

CREATE TABLE IF NOT EXISTS leads (
    -- ---- From the collector, written by n8n ("FB Lead Intake") ----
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
    country             TEXT NOT NULL DEFAULT 'BD',
    lead_source         TEXT NOT NULL DEFAULT 'Meta Ad Library',

    -- ---- Layer 1 + 2, written by n8n ----
    hard_filter_passed  BOOLEAN,
    hard_filter_reason  TEXT,
    rule_score          INTEGER,
    lead_priority       TEXT,           -- High / Medium / Low / Disqualified (playbook 5.3)

    -- ---- Layer 3, written by classify.py on the PC through n8n ("Lead AI Result") ----
    ai_niche            TEXT,
    ai_is_seller        BOOLEAN,
    ai_suspicious       BOOLEAN,
    ai_reason           TEXT,
    ai_model            TEXT,
    ai_checked_at       TIMESTAMPTZ,    -- NULL = waiting for the AI

    -- ---- Status ----
    auto_status         TEXT,           -- written by automation only
    status              TEXT NOT NULL DEFAULT 'New Lead',   -- pipeline status, edited by people (playbook 6.2)

    -- ---- Written by people only (NocoDB) ----
    human_relevant      BOOLEAN,        -- Layer 4 human check
    contact_channel     TEXT,           -- Messenger, WhatsApp, Phone, Email
    last_contact_at     DATE,
    next_followup_at    DATE,
    next_action         TEXT,
    notes               TEXT,

    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS do_not_contact (
    page_id     TEXT PRIMARY KEY,
    reason      TEXT,
    added_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS leads_status_idx   ON leads (status);
CREATE INDEX IF NOT EXISTS leads_score_idx    ON leads (rule_score DESC);
CREATE INDEX IF NOT EXISTS leads_followup_idx ON leads (next_followup_at) WHERE next_followup_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS leads_ai_queue_idx ON leads (rule_score DESC)
    WHERE status = 'Researching' AND ai_checked_at IS NULL;

-- Keeps human work and automation apart:
--  * Automation writes auto_status. People edit status (in NocoDB).
--  * A new auto_status is copied into status only while the lead is still in an
--    automatic stage, so automation can never undo 'Contacted', 'Replied', etc.
--  * A page on the do-not-contact list is never inserted again, and an existing
--    row for it is always marked 'Do Not Contact'.
--  * When a lead goes back to 'Researching' (collected again later), the AI
--    check is cleared so the PC classifies it again.
CREATE OR REPLACE FUNCTION protect_lead_status() RETURNS trigger AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM do_not_contact d WHERE d.page_id = NEW.page_id) THEN
        IF TG_OP = 'INSERT' THEN
            RETURN NULL;                -- skip: also skips the ON CONFLICT update
        END IF;
        NEW.status := 'Do Not Contact';
    ELSIF NEW.auto_status IS NOT NULL AND (
            TG_OP = 'INSERT'
            OR (NEW.auto_status IS DISTINCT FROM OLD.auto_status
                AND OLD.status IN ('New Lead', 'Researching', 'Low Priority', 'Qualified', 'Disqualified'))
          ) THEN
        NEW.status := NEW.auto_status;
    END IF;

    IF TG_OP = 'UPDATE' AND NEW.auto_status = 'Researching'
       AND OLD.auto_status IS DISTINCT FROM 'Researching' THEN
        NEW.ai_checked_at := NULL;
    END IF;

    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS leads_protect_status ON leads;
CREATE TRIGGER leads_protect_status
    BEFORE INSERT OR UPDATE ON leads
    FOR EACH ROW EXECUTE FUNCTION protect_lead_status();
