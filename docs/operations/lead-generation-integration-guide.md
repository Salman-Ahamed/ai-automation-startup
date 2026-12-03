# Lead Generation — Integration Guide (Connecting Everything)

**Project:** AI Automation Startup  
**Document Type:** Integration & Operating Guide  
**Document Version:** 2.0  
**Document Status:** Draft for Review  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Responsible Role:** Lead Generation Owner  
**Prerequisite:** Every item in the [Installation Guide](lead-generation-installation-guide.md) checklist is done.  
**Specification:** [Facebook Business Lead Generation System](facebook-lead-generation-system.md)  
**Related Decision:** [D-012](../decisions/business-decisions.md)

---

## 1. How the Pieces Work Together

Every connection starts from the PC. The VPS never connects to the PC, so nothing on the home network is opened.

```
PC (home internet, GPU)                                    VPS (production + lead DB)
───────────────────────                                    ──────────────────────────
keywords.txt                                               existing n8n (HTTPS domain)
     │                                                       Workflow 1 "FB Lead Intake"
collect.py                                                     Webhook POST /fb-leads (X-Lead-Token)
 ├─ MetaAdsCollector  → active BD ads                          Filter and Score (Layer 1 + 2)
 ├─ group by page, remove duplicates                           Save Lead → leadgen-postgres
 ├─ facebook-pages-scraper → phone, email, website           Workflow 2 "Lead AI Queue"
 ├─ phonenumbers → valid +8801XXXXXXXXX only                   Webhook GET /lead-ai-queue
 └─ POST one lead per page ───── HTTPS ─────────────▶          Get Queue → Respond (20 leads)
                                                             Workflow 3 "Lead AI Result"
classify.py                                                    Webhook POST /lead-ai-result
 ├─ GET  /lead-ai-queue  ◀──────── HTTPS ───────────           Validate AI Result
 ├─ Ollama gemma4:26b (localhost, Layer 3)                     Save AI Result → leadgen-postgres
 └─ POST /lead-ai-result ───────── HTTPS ───────────▶
                                                           leadgen-postgres (127.0.0.1:5433)
NocoDB (Docker Desktop) ◀─── SSH tunnel :5433 ──────────     leads, do_not_contact, trigger
Human check (Layer 4) → personal outreach
```

| Layer | Where It Happens | File |
|---|---|---|
| Collection, de-duplication, phone validation | PC | `tools/lead-generation/collector/collect.py` |
| Layer 1 hard filters + Layer 2 score + priority | n8n Code node | `tools/lead-generation/n8n/score-lead.js` |
| Layer 3 AI classification | PC (Ollama) | `tools/lead-generation/collector/classify.py` |
| AI result checking | n8n Code node | `tools/lead-generation/n8n/validate-ai-result.js` |
| Layer 4 human check, CRM fields, follow-ups | NocoDB on the PC | — |
| Status protection, do-not-contact, AI re-queue | PostgreSQL trigger | `tools/lead-generation/vps/init/01-leads.sql` |

### 1.1 Lead Status Flow

Automation writes only `auto_status`. A database trigger copies it into `status` **only while the lead is still in an automatic stage**. Once a person sets `status` to `Contacted` or later, automation can refresh the data but never changes that status.

```
New Lead → Disqualified        (failed a hard filter, or AI says suspicious / not a seller)
         → Low Priority        (passed filters, score below 60)
         → Researching         (score 60+, waiting for the AI on the PC;
                                also stays here if the AI answer was unclear → a person checks it)
         → Qualified           (AI says genuine seller, not suspicious) → human check
                                    → Contacted → Replied → ... (set by people, playbook 6.2)
Page in do_not_contact → never inserted again; an existing row is marked Do Not Contact
```

The trigger also clears `ai_checked_at` when a lead returns to `Researching` (for example, collected again after 30 days with new ads), so the AI checks it again.

### 1.2 Columns

| Group | Columns | Written By |
|---|---|---|
| Page data | `page_id`, `page_name`, `page_url`, `category`, `followers`, `phone`, `email`, `website`, `intro`, `active_ads`, `max_running_days`, `message_cta`, `sample_ad_text`, `keyword`, `country`, `lead_source` | n8n (from the collector) |
| Layer 1 + 2 | `hard_filter_passed`, `hard_filter_reason`, `rule_score`, `lead_priority` | n8n |
| Layer 3 | `ai_niche`, `ai_is_seller`, `ai_suspicious`, `ai_reason`, `ai_model`, `ai_checked_at` | `classify.py` through n8n |
| Status | `auto_status` (automation), `status` (people, via the trigger for automatic stages) | — |
| CRM (playbook 6.1) | `human_relevant`, `contact_channel`, `last_contact_at`, `next_followup_at`, `next_action`, `notes` | People only, in NocoDB |
| Time | `first_seen_at`, `updated_at` | Database |

---

## 2. Step 1 — Create the Shared Secret Token

The collector and the classifier prove they are ours with a secret header. Generate one value:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Save it in your password manager. It is called **LEAD_TOKEN** below.

---

## 3. Step 2 — Create the n8n Credentials

Open your n8n → **Credentials** → **Add credential**.

### 3.1 Header Auth (for the webhooks)

| Field | Value |
|---|---|
| Credential type | Header Auth |
| Credential name | `Lead Collector Token` |
| Name (header) | `X-Lead-Token` |
| Value | your LEAD_TOKEN |

### 3.2 Postgres (for the leads database)

| Field | Value |
|---|---|
| Credential type | Postgres |
| Credential name | `Leads DB` |
| Host | `leadgen-postgres` (the container name on `leadgen-net`) |
| Database | `leads` |
| User | `leadgen_app` (value of `LEADS_APP_USER` in the VPS `.env`) |
| Password | value of `LEADS_APP_PASSWORD` in the VPS `.env` |
| Port | `5432` |
| SSL | Disable |

If n8n does not run in Docker, use Host `127.0.0.1` and Port `5433`.

**Check:** n8n reports the connection test as successful.

---

## 4. Step 3 — Build the Three n8n Workflows

Node names matter: Code nodes refer to other nodes by name.

### 4.1 Workflow 1 — `FB Lead Intake`

| # | Node (Name) | Settings |
|---|---|---|
| 1 | Webhook | HTTP Method POST; Path `fb-leads`; Authentication Header Auth → `Lead Collector Token`; Respond Immediately |
| 2 | Code — `Filter and Score` | Mode Run Once for Each Item; paste the whole of `tools/lead-generation/n8n/score-lead.js` |
| 3 | Postgres — `Save Lead` | Credential `Leads DB`; Operation Insert or Update; Schema/Table `public` / `leads`; Mapping Column Mode Map Automatically; Column to match on `page_id` |

That is all. Do-not-contact, status protection and the AI re-queue are handled by the database trigger.

### 4.2 Workflow 2 — `Lead AI Queue`

| # | Node (Name) | Settings |
|---|---|---|
| 1 | Webhook | HTTP Method **GET**; Path `lead-ai-queue`; Header Auth → `Lead Collector Token`; Respond: Using 'Respond to Webhook' Node |
| 2 | Postgres — `Get Queue` | Operation Execute Query; query below; **Settings → Always Output Data: ON** |
| 3 | Respond to Webhook | Respond With: All Incoming Items |

```sql
SELECT page_id, page_name, category, sample_ad_text
FROM leads
WHERE status = 'Researching' AND ai_checked_at IS NULL
ORDER BY rule_score DESC
LIMIT 20;
```

When the queue is empty, n8n answers `[{}]`; `classify.py` treats that as "nothing to do".

### 4.3 Workflow 3 — `Lead AI Result`

| # | Node (Name) | Settings |
|---|---|---|
| 1 | Webhook | HTTP Method POST; Path `lead-ai-result`; Header Auth → `Lead Collector Token`; Respond Immediately |
| 2 | Code — `Validate AI Result` | Mode Run Once for Each Item; paste `tools/lead-generation/n8n/validate-ai-result.js` |
| 3 | Postgres — `Save AI Result` | Operation **Update**; Table `public` / `leads`; Map Automatically; Column to match on `page_id` |

`Validate AI Result` keeps only the AI columns and accepts only `Qualified`, `Disqualified` or `Researching` as `auto_status`. Even with the token, a request cannot change `status`, notes or contact details.

### 4.4 Keep n8n Light and Get Told About Failures

- In each of the three workflows: **Settings → Save successful production executions: Do not save**. Failed executions are still saved for debugging, and the production n8n database does not grow by hundreds of rows a day.
- Optional (Product Development Roadmap 10.4): create a workflow `Lead Errors` with an **Error Trigger** node followed by a Telegram or Email node, and select it under **Settings → Error Workflow** in the three workflows.

### 4.5 Activate

Turn the three workflows **Active** (newer n8n versions call this **Publish**). Production URLs:

- `https://n8n.YOUR_DOMAIN/webhook/fb-leads`
- `https://n8n.YOUR_DOMAIN/webhook/lead-ai-queue`
- `https://n8n.YOUR_DOMAIN/webhook/lead-ai-result`

---

## 5. Step 4 — Configure the PC and Test End to End

### 5.1 Fill in `collector/.env`

| Setting | Value |
|---|---|
| `N8N_WEBHOOK_URL`, `N8N_AI_QUEUE_URL`, `N8N_AI_RESULT_URL` | the three production URLs above |
| `LEAD_TOKEN` | your LEAD_TOKEN, exactly the same as in n8n |
| `OLLAMA_MODEL` | `gemma4:26b` (or the model chosen in the Week 1 test) |
| `MAX_PAGES_PER_RUN` | `20` for the first run, later `150` or lower |
| `PAGE_DELAY_MIN` / `PAGE_DELAY_MAX` | keep `6` / `12` seconds or slower |

Edit `keywords.txt`: one niche only at the start, mixing Bangla, English and Banglish words that real sellers use.

### 5.2 Fake Lead Test

```powershell
$url = 'https://n8n.YOUR_DOMAIN/webhook/fb-leads'; $token = 'YOUR_LEAD_TOKEN'
$body = '{"page_id":"test-001","page_name":"Test Glow BD","category":"Health/beauty","followers":12000,"phone":"+8801712345678","active_ads":3,"max_running_days":45,"message_cta":true,"sample_ad_text":"Original Korean skincare. Inbox to order.","keyword":"test"}'
Invoke-RestMethod -Method Post -Uri $url -ContentType 'application/json; charset=utf-8' -Headers @{ 'X-Lead-Token' = $token } -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

1. In NocoDB (Step 6): `test-001` has `rule_score` 100, `lead_priority` High, `status` Researching.
2. Run `python classify.py`. **Check:** the log shows `Qualified    Test Glow BD`; NocoDB shows `status` Qualified and `ai_model` gemma4:26b.
3. Set `status` to `Contacted` in NocoDB, then send the same POST again. **Check:** `status` stays `Contacted`.
4. Send the POST with a wrong token. **Check:** HTTP 401 or 403 and nothing changes.
5. Delete the test row.

### 5.3 First Real Run

```powershell
python collect.py --dry-run     # prints leads, sends nothing
python collect.py
python classify.py
```

**Check:** `Sent: <page name>` lines, then classification lines; n8n shows no failed executions.

---

## 6. Step 5 — Connect NocoDB to the Leads Database

With the SSH tunnel open (Installation Guide C2):

1. Open http://localhost:8080 → create a base → connect an **external data source** (PostgreSQL). Menu wording depends on the NocoDB version.
2. Host `host.docker.internal`, Port `5433`, Database `leads`, User `leadgen_app`, Password from the VPS `.env`, SSL off. Test, then save.
3. Create these views on the `leads` table:

| View Name | Filter | Sort |
|---|---|---|
| To Check | `status` = Qualified; `human_relevant` is blank; `rule_score` ≥ 70 | `rule_score` descending |
| Next Batch (60–69) | `status` = Qualified; `human_relevant` is blank; `rule_score` < 70 | `rule_score` descending |
| AI Unsure | `status` = Researching; `ai_checked_at` is not blank | `updated_at` ascending |
| Waiting for AI | `status` = Researching; `ai_checked_at` is blank | `updated_at` ascending |
| Follow-up Due | `status` = Contacted; `next_followup_at` ≤ today | `next_followup_at` ascending |
| My Pipeline | `status` is not New Lead, Researching, Low Priority, Qualified, Disqualified | `updated_at` descending |

Hide long columns (`sample_ad_text`, `intro`, `ai_reason`) in the grid and open a row to read them.

Type `status` values exactly as in the [Client Acquisition Playbook](../03-client-acquisition-playbook.md), section 6.2 (for example `Contacted`, `Replied`, `Interested`, `Discovery Scheduled`, `Won`, `Lost`, `On Hold`, `Not Interested`). A misspelt value drops out of the views.

---

## 7. Step 6 — The Human Check and Outreach (Layer 4)

For each lead in **To Check**:

1. Open the `page_url`. Spend about 30 seconds.
2. Confirm: real business, sells to customers, takes orders by message, still advertising.
3. Set `human_relevant` to true or false. If false, write why in `notes`.
4. If relevant, contact the business personally, following Section 7 of the [Client Acquisition Playbook](../03-client-acquisition-playbook.md).
5. Immediately set `status` = `Contacted`, `contact_channel`, `last_contact_at` = today, `next_followup_at` = today + 4 days, and `next_action`.
6. No reply: one follow-up on day 4–5, a final one on day 9–10, then stop (`Not Interested` or `Lost`), as in playbook 9.1.
7. If a business asks not to be contacted, add it to the do-not-contact list the same day (Section 8.2).

Never bulk-send messages. Never copy one message to many pages without personalising it.

When a prospect shows interest, continue with the [Customer Discovery Playbook](../04-customer-discovery.md) and the [Customer Discovery Template](../templates/customer-discovery-template.md).

---

## 8. Step 7 — Daily Routine and Maintenance

### 8.1 Run Everything Every Day

`run-daily.ps1` runs `collect.py`, then `classify.py`, and unloads the model from the GPU at the end. No tunnel is needed.

**Task Scheduler** → **Create Basic Task** → Daily (for example 10:30) → **Start a program**:

- Program: `powershell.exe`
- Arguments: `-ExecutionPolicy Bypass -File "C:\path\to\collector\run-daily.ps1"`

If the PC is off at that time, nothing is lost: leads wait in the database and are classified on the next run. (macOS/Linux: `run-daily.sh` with `cron`.)

### 8.2 Add a Page to the Do-Not-Contact List

On the VPS, in `/opt/leadgen/repo/tools/lead-generation/vps` (or add the row to `do_not_contact` in NocoDB):

```bash
source .env
docker exec -e PGPASSWORD="$LEADS_APP_PASSWORD" leadgen-postgres psql -h 127.0.0.1 -U "$LEADS_APP_USER" -d leads -c "
INSERT INTO do_not_contact (page_id, reason) VALUES ('PAGE_ID_HERE', 'asked not to be contacted') ON CONFLICT DO NOTHING;
UPDATE leads SET status = 'Do Not Contact' WHERE page_id = 'PAGE_ID_HERE';"
```

### 8.3 Delete a Lead (Removal Request)

Add the page to `do_not_contact` first (8.2), then:

```bash
docker exec -e PGPASSWORD="$LEADS_APP_PASSWORD" leadgen-postgres psql -h 127.0.0.1 -U "$LEADS_APP_USER" -d leads -c "DELETE FROM leads WHERE page_id = 'PAGE_ID_HERE';"
```

The trigger blocks any later insert of that page, so it is never collected again.

### 8.4 Measure Lead Quality (Every Batch)

```sql
SELECT count(*) FILTER (WHERE human_relevant)                        AS relevant,
       count(*) FILTER (WHERE human_relevant IS NOT NULL)            AS checked,
       round(100.0 * count(*) FILTER (WHERE human_relevant)
             / NULLIF(count(*) FILTER (WHERE human_relevant IS NOT NULL), 0), 1) AS relevance_pct
FROM leads;
```

Target: **85% or higher**. If it is lower, read the notes on the wrong leads and adjust:

| Wrong Lead Pattern | Where to Fix |
|---|---|
| Agencies, resellers, news pages getting through | `EXCLUDED_CATEGORY_WORDS` in `score-lead.js` |
| Big brands getting through | `MAX_FOLLOWERS` in `score-lead.js` |
| Pages that do not take orders by message | `MESSAGE_WORDS` / `MESSAGE_LINK_PARTS` in `collect.py` |
| Good pages scored too low | Points and thresholds in `score-lead.js` |
| AI wrong on niche or seller | `SYSTEM_PROMPT` in `classify.py`, or a larger model (`OLLAMA_MODEL`) |

After editing a Code node file, paste the new version into the matching n8n node and save. To re-run the AI on all Researching leads after a model change, set `ai_checked_at` to empty for them. Record significant rule changes in the [Business Decisions Log](../decisions/business-decisions.md).

### 8.5 Weekly Health Check

- [ ] Run a small collection (`meta-ads-collector ... -n 20`) and confirm ads still come back.
- [ ] Check n8n **Executions** for failed runs of the three workflows.
- [ ] Update the Python tools: `pip install -U -r requirements.txt`.
- [ ] Back up the database (Installation Guide, F3).

---

## 9. End-to-End Troubleshooting

| Symptom | Where to Look | Fix |
|---|---|---|
| Collector: "Could not reach n8n" | URL / n8n | Check `N8N_WEBHOOK_URL`; workflow active; production URL uses `/webhook/`, not `/webhook-test/` |
| Collector or classifier: HTTP 401 / 403 | Header Auth | LEAD_TOKEN in `.env` and in the n8n credential must match exactly |
| Classifier: "Could not get the AI queue" | Workflow 2 | Active? Webhook method GET? Respond to Webhook node present? |
| Classifier: "returned only leads already handled" | Workflow 3 | `Save AI Result` must be Update matched on `page_id`; `ai_checked_at` must reach the database |
| `Save Lead` fails with an unknown column | Code node | Paste the current `score-lead.js` |
| n8n: "getaddrinfo ENOTFOUND leadgen-postgres" | Docker network | Installation Guide B4 |
| Many leads stay in Waiting for AI | PC | `classify.py` not running daily, or Ollama not started |
| Many leads in AI Unsure | AI answers unreadable | Run `classify.py --test` on one of them; consider another model |
| Status changed back by automation | Trigger | Should not happen; check `\d leads` shows `leads_protect_status` |
| All `phone` values empty | Page scraper | Login wall or layout change; update the package; contact through Messenger meanwhile |

---

## 10. Phase 2 (Later, Optional)

- **Website check with Crawl4AI:** for leads with a `website`, crawl the home page and look for chat widgets; add the result as a new column and a score rule.
- **Weekly "still active?" check:** re-run MetaAdsCollector for `Qualified` pages (`--page-ids`) before outreach.
- **Browser fallback:** if MetaAdsCollector breaks for more than a few days, build a Playwright + Camoufox collector that produces the same JSON as `collect.py`, so nothing on the VPS changes.
- **Shared review screen:** if several people review leads daily, move NocoDB to the VPS (about 300 MB more, capped) and reach it through the tunnel.

---

## 11. Testing Status

| Part | Status |
|---|---|
| Database schema, status-protection trigger, do-not-contact blocking, AI re-queue, least-privilege app user | Tested on PostgreSQL 16 (nine scenarios) |
| `collect.py` logic (grouping, de-duplication, phone validation, sending with token, skip already-sent) | Tested with mocked data (version 1.0) |
| `classify.py` (queue, Ollama call, unreadable answer, result posting, `--test`) | Tested with a mocked n8n and a mocked Ollama |
| n8n Code nodes `score-lead.js`, `validate-ai-result.js` | Tested with Node.js and mocked n8n inputs |
| `vps/docker-compose.yml` | YAML validated; not yet started on the VPS |
| n8n node settings, NocoDB connection, `run-daily.ps1` on Windows | **Not yet tested** — Sections 4–5 are the first live test |
| Live collection from Facebook, Gemma 4 on Bangladeshi ads | **Not yet tested** — Installation Guide Part A is the first live test |

## 12. Related Documents

- [Installation Guide](lead-generation-installation-guide.md)
- [Facebook Business Lead Generation System](facebook-lead-generation-system.md)
- [Client Acquisition & Lead Generation Playbook](../03-client-acquisition-playbook.md)
- [Business Decisions Log](../decisions/business-decisions.md) — D-011, D-012
