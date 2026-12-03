# Lead Generation — Integration Guide (Connecting Everything)

**Project:** AI Automation Startup  
**Document Type:** Integration & Operating Guide  
**Document Version:** 1.0  
**Document Status:** Draft for Review  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Responsible Role:** Lead Generation Owner  
**Prerequisite:** Every item in the [Installation Guide](lead-generation-installation-guide.md) checklist is done.  
**Specification:** [Facebook Business Lead Generation System](facebook-lead-generation-system.md)

---

## 1. How the Pieces Work Together

```
LOCAL COMPUTER (home internet)                         VPS (all ports on 127.0.0.1)
─────────────────────────────                          ────────────────────────────
keywords.txt                                           n8n workflow "FB Lead Pipeline"
     │                                                   1 Webhook  (checks X-Lead-Token)
collect.py                                               2 Filter and Score  (Layer 1 + 2)
 ├─ MetaAdsCollector  → active BD ads                    3 Save Lead  → PostgreSQL "leads"
 ├─ group ads by page, remove duplicates                 4 Needs AI?  (only auto_status = Researching)
 ├─ facebook-pages-scraper → phone, email, website       5 Build AI Request
 ├─ phonenumbers → valid +8801XXXXXXXXX only             6 Ask Ollama  (qwen3)
 └─ POST one lead per page ──── SSH tunnel ────────▶     7 Parse AI Result  (Layer 3)
                                                         8 Save AI Result → PostgreSQL
                                                                 │
                                         NocoDB (through the tunnel) ◀┘
                                         Human check (Layer 4) → personal outreach
```

| Layer | Where It Happens | File |
|---|---|---|
| Collection, de-duplication, phone validation | Local computer | `tools/lead-generation/collector/collect.py` |
| Layer 1 hard filters + Layer 2 score | n8n Code node | `tools/lead-generation/n8n/score-lead.js` |
| Layer 3 AI classification | n8n + Ollama | `tools/lead-generation/n8n/build-ollama-request.js`, `parse-ai-result.js` |
| Layer 4 human check | NocoDB | — |
| Status protection, do-not-contact | PostgreSQL trigger | `tools/lead-generation/vps/init/01-leads.sql` |

### 1.1 Lead Status Flow

n8n writes only the `auto_status` column. A database trigger copies it into `status` **only while the lead is still in an automatic stage**. Once a person sets `status` to something like `Contacted`, the automation can refresh the data but can never change that status.

```
New Lead → Disqualified        (failed a hard filter, or AI says suspicious / not a seller)
         → Low Priority        (passed filters, score below 60)
         → Researching         (score 60+, waiting for AI; also if the AI answer was unreadable)
         → Qualified           (AI says genuine seller, not suspicious) → human check
                                    → Contacted → Replied → ... (set by people)
Any page in do_not_contact → Do Not Contact (always)
```

---

## 2. Step 1 — Open the Tunnel

On the local computer, keep this running while you work in n8n or NocoDB:

```bash
ssh -N -L 5678:127.0.0.1:5678 -L 8080:127.0.0.1:8080 root@YOUR_VPS_IP
```

---

## 3. Step 2 — Create the Shared Secret Token

The collector proves it is ours by sending a secret header. Generate one value and use it in two places.

```bash
openssl rand -hex 32
```

(Windows without OpenSSL: `python -c "import secrets; print(secrets.token_hex(32))"`)

Save it in your password manager. It is called **LEAD_TOKEN** below.

---

## 4. Step 3 — Create the n8n Credentials

Open http://localhost:5678 → **Credentials** (left menu, or **Overview → Credentials**) → **Add credential**.

### 4.1 Header Auth (for the webhook)

| Field | Value |
|---|---|
| Credential type | Header Auth |
| Name (credential name) | `Lead Collector Token` |
| Name (header) | `X-Lead-Token` |
| Value | your LEAD_TOKEN |

### 4.2 Postgres (for the leads database)

| Field | Value |
|---|---|
| Credential type | Postgres |
| Credential name | `Leads DB` |
| Host | `postgres` |
| Database | `leads` |
| User | value of `POSTGRES_USER` in the VPS `.env` (default `leadgen`) |
| Password | value of `POSTGRES_PASSWORD` in the VPS `.env` |
| Port | `5432` |
| SSL | Disable |

The host is `postgres` (the Docker service name), not `localhost`. Inside the n8n container, `localhost` means n8n itself.

Click **Save**. **Check:** n8n reports the connection test as successful.

---

## 5. Step 4 — Build the n8n Workflow

Create a new workflow named **FB Lead Pipeline**. Add the nodes below in order and connect each one to the next. Node names matter: two Code nodes refer to `Filter and Score` by name.

### Node 1 — Webhook

| Setting | Value |
|---|---|
| HTTP Method | POST |
| Path | `fb-leads` |
| Authentication | Header Auth → `Lead Collector Token` |
| Respond | Immediately |

### Node 2 — Code, named `Filter and Score`

| Setting | Value |
|---|---|
| Mode | Run Once for Each Item |
| Language | JavaScript |
| Code | paste the whole of `tools/lead-generation/n8n/score-lead.js` |

### Node 3 — Postgres, named `Save Lead`

| Setting | Value |
|---|---|
| Credential | `Leads DB` |
| Operation | Insert or Update |
| Schema / Table | `public` / `leads` |
| Mapping Column Mode | Map Automatically |
| Column to match on | `page_id` |

### Node 4 — If, named `Needs AI?`

Condition (String → is equal to):

- Value 1 (expression): `{{ $('Filter and Score').item.json.auto_status }}`
- Value 2: `Researching`

Connect only the **true** output to Node 5. Leave the false output empty.

### Node 5 — Code, named `Build AI Request`

Mode: Run Once for Each Item. Paste `tools/lead-generation/n8n/build-ollama-request.js`.  
If you pulled a model other than `qwen3:8b`, change the `MODEL` line at the top.

### Node 6 — HTTP Request, named `Ask Ollama`

| Setting | Value |
|---|---|
| Method | POST |
| URL | `http://ollama:11434/api/chat` |
| Authentication | None |
| Send Body | On |
| Body Content Type | JSON |
| Specify Body | Using JSON |
| JSON | `{{ $json.ollama_body }}` (expression) |
| Options → Timeout | `180000` |

### Node 7 — Code, named `Parse AI Result`

Mode: Run Once for Each Item. Paste `tools/lead-generation/n8n/parse-ai-result.js`.

### Node 8 — Postgres, named `Save AI Result`

Same settings as Node 3 (Insert or Update, table `leads`, Map Automatically, match on `page_id`).

### 5.1 Test the Workflow Before Activating

1. Open Node 1 and copy its **Test URL** (it contains `/webhook-test/fb-leads`).
2. Click **Execute workflow** (n8n now waits for one test call).
3. In a second terminal on the local computer (tunnel open), send a fake lead:

**macOS / Linux**

```bash
curl -X POST http://localhost:5678/webhook-test/fb-leads \
  -H "Content-Type: application/json" -H "X-Lead-Token: YOUR_LEAD_TOKEN" \
  -d '{"page_id":"test-001","page_name":"Test Glow BD","category":"Health/beauty","followers":12000,"phone":"+8801712345678","active_ads":3,"max_running_days":45,"message_cta":true,"sample_ad_text":"অরিজিনাল কোরিয়ান স্কিনকেয়ার। অর্ডার করতে ইনবক্স করুন।","keyword":"test"}'
```

**Windows (PowerShell)**

```powershell
$body = '{"page_id":"test-001","page_name":"Test Glow BD","category":"Health/beauty","followers":12000,"phone":"+8801712345678","active_ads":3,"max_running_days":45,"message_cta":true,"sample_ad_text":"Original Korean skincare. Inbox to order.","keyword":"test"}'
Invoke-RestMethod -Method Post -Uri http://localhost:5678/webhook-test/fb-leads -ContentType 'application/json; charset=utf-8' -Headers @{ 'X-Lead-Token' = 'YOUR_LEAD_TOKEN' } -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
```

**Check:** every node turns green; `Filter and Score` shows `rule_score: 100` and `auto_status: Researching`; `Parse AI Result` shows `auto_status: Qualified`.

Also test the security: send the same request with a wrong token. **Check:** n8n rejects it (HTTP 403 or 401) and no execution runs.

4. Delete the test row afterwards (Section 9.3) or keep it as an example.

### 5.2 Activate

Turn the workflow **Active** (the toggle at the top; newer n8n versions call this **Publish**). The collector uses the **Production URL**: `http://localhost:5678/webhook/fb-leads` (without `-test`).

---

## 6. Step 5 — Configure the Collector

On the local computer, in `tools/lead-generation/collector`:

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Edit `.env`:

| Setting | Value |
|---|---|
| `N8N_WEBHOOK_URL` | `http://localhost:5678/webhook/fb-leads` (leave as is) |
| `LEAD_TOKEN` | your LEAD_TOKEN, exactly the same as in n8n |
| `VPS_SSH` | `root@YOUR_VPS_IP` |
| `MAX_PAGES_PER_RUN` | keep `150` or lower at the start |
| `PAGE_DELAY_MIN` / `PAGE_DELAY_MAX` | keep `6` / `12` seconds or slower |

Edit `keywords.txt`: one niche only at the start. Mix Bangla, English, and Banglish words that real sellers use in their ads.

### 6.1 Dry Run (Nothing Is Sent)

```bash
python collect.py --dry-run        # macOS/Linux: python3, with .venv active
```

**Check:** leads are printed as JSON. Look at a few: do the page names, phone numbers, and `message_cta` values match what you see on Facebook?

### 6.2 First Real Run

With the tunnel open (Step 1):

```bash
python collect.py
```

**Check:** the log shows `Sent: <page name>` lines, and n8n → **Executions** shows successful runs.

---

## 7. Step 6 — Connect NocoDB to the Leads Database

1. Open http://localhost:8080.
2. Create a new base and choose to connect an **external data source** (PostgreSQL). The menu wording depends on the NocoDB version.
3. Enter: Host `postgres`, Port `5432`, Database `leads`, User and Password from the VPS `.env`, SSL off. Test the connection, then save.
4. Open the `leads` table and create these views:

| View Name | Filter | Sort |
|---|---|---|
| To Check | `status` = `Qualified` and `human_relevant` is empty | `rule_score` descending |
| Waiting for AI | `status` = `Researching` | `updated_at` ascending |
| My Pipeline | `status` is not in New Lead, Researching, Low Priority, Qualified, Disqualified | `updated_at` descending |

Hide long columns (`sample_ad_text`, `intro`) in the grid and open a row to read them.

---

## 8. Step 7 — The Human Check (Layer 4)

For each lead in **To Check**:

1. Open the `page_url`. Spend about 30 seconds.
2. Confirm: real business, sells to customers, takes orders by message, still advertising (open the Ad Library link if unsure).
3. Set `human_relevant` to true or false. Add a short note if false (why it was wrong).
4. If relevant, contact the business personally, following Section 7 of the [Client Acquisition Playbook](../03-client-acquisition-playbook.md). Then set `status` to `Contacted`.
5. If a business asks not to be contacted, add it to the do-not-contact list (Section 9.2) the same day.

Never bulk-send messages. Never copy one message to many pages without personalising it.

---

## 9. Step 8 — Daily Routine and Maintenance

### 9.1 Run the Collector Every Day

The scripts open the tunnel, run the collector, and close the tunnel. They need SSH key login (Installation Guide, B7).

**macOS / Linux**

```bash
chmod +x run-daily.sh
./run-daily.sh
```

To run automatically every day at 10:30, add this line with `crontab -e` (change the path):

```
30 10 * * * /home/YOU/ai-automation-startup/tools/lead-generation/collector/run-daily.sh >> /home/YOU/collector.log 2>&1
```

**Windows**

```powershell
powershell -ExecutionPolicy Bypass -File .\run-daily.ps1
```

To schedule it: **Task Scheduler** → **Create Basic Task** → Daily → Action **Start a program**:

- Program: `powershell.exe`
- Arguments: `-ExecutionPolicy Bypass -File "C:\path\to\collector\run-daily.ps1"`

The computer must be on and connected at that time.

### 9.2 Add a Page to the Do-Not-Contact List

On the VPS:

```bash
cd /opt/ai-automation-startup/tools/lead-generation/vps
docker compose exec postgres psql -U leadgen -d leads -c \
  "INSERT INTO do_not_contact (page_id, reason) VALUES ('PAGE_ID_HERE', 'asked not to be contacted') ON CONFLICT DO NOTHING;
   UPDATE leads SET status = 'Do Not Contact' WHERE page_id = 'PAGE_ID_HERE';"
```

The trigger also keeps this page marked `Do Not Contact` if the collector finds it again.

### 9.3 Delete a Lead (for Example, a Removal Request)

```bash
docker compose exec postgres psql -U leadgen -d leads -c "DELETE FROM leads WHERE page_id = 'PAGE_ID_HERE';"
```

Keep the page in `do_not_contact` so it is not collected again as a new lead.

### 9.4 Measure Lead Quality (Every Batch)

```bash
docker compose exec postgres psql -U leadgen -d leads -c "
SELECT count(*) FILTER (WHERE human_relevant)                        AS relevant,
       count(*) FILTER (WHERE human_relevant IS NOT NULL)            AS checked,
       round(100.0 * count(*) FILTER (WHERE human_relevant)
             / NULLIF(count(*) FILTER (WHERE human_relevant IS NOT NULL), 0), 1) AS relevance_pct
FROM leads;"
```

Target: **85% or higher**. If it is lower, read the notes on the wrong leads and adjust:

| Wrong Lead Pattern | Where to Fix |
|---|---|
| Agencies, resellers, news pages getting through | `EXCLUDED_CATEGORY_WORDS` in `score-lead.js` |
| Big brands getting through | `MAX_FOLLOWERS` in `score-lead.js` |
| Pages that do not take orders by message | `MESSAGE_WORDS` / `MESSAGE_LINK_PARTS` in `collect.py` |
| Good pages scored too low | Points and thresholds in `score-lead.js` |
| AI wrong on niche or seller | The system text in `build-ollama-request.js`, or a larger model |

After editing a Code node file, paste the new version into the matching n8n node and save. Record significant rule changes in the [Business Decisions Log](../decisions/business-decisions.md).

### 9.5 Weekly Health Check

- [ ] Run a small collection (`-n 20`) and confirm ads still come back.
- [ ] Check n8n **Executions** for errors.
- [ ] Update the Python tools: `pip install -U -r requirements.txt`.
- [ ] Back up the database (Installation Guide, F3).

---

## 10. End-to-End Troubleshooting

| Symptom | Where to Look | Fix |
|---|---|---|
| Collector: "Could not reach n8n" | Tunnel | Open the tunnel; check port 5678 is not used by another tunnel |
| Collector: "Stopped after 3 failed sends" | n8n | Workflow not active, wrong URL, or wrong LEAD_TOKEN |
| n8n returns 403 / 401 | Header Auth | LEAD_TOKEN in `.env` and in the n8n credential must match exactly |
| Leads arrive but `Save Lead` fails with an unknown column | Code node | Paste the current `score-lead.js`; it outputs only existing columns |
| `Ask Ollama` times out | Ollama | Model too large for the VPS; use `qwen3:4b`; check `docker compose logs ollama` |
| `Ask Ollama` says model not found | Model name | `MODEL` in `build-ollama-request.js` must match `ollama list` |
| Many leads stay `Researching` | AI step | Check `Parse AI Result` output; the AI answer could not be read |
| Status changed back by automation | Trigger | Should not happen; check that `01-leads.sql` ran (the trigger exists): `\d leads` shows `leads_protect_status` |
| All `phone` values empty | Page scraper | Login wall or layout change; update the package; contact through Messenger meanwhile |
| Same page sent again | State file | `state.sqlite3` was deleted or `RESEND_AFTER_DAYS` passed; the database upsert prevents duplicate rows |

---

## 11. Phase 2 (Later, Optional)

- **Website check with Crawl4AI:** for leads with a `website`, crawl the home page and look for chat widgets. Add the result as a new column and a score rule.
- **Weekly "still active?" check:** re-run MetaAdsCollector for `Qualified` pages (`--page-ids`) before outreach.
- **Browser fallback:** if MetaAdsCollector breaks for more than a few days, build a Playwright + Camoufox collector that produces the same JSON as `collect.py`, so nothing on the VPS changes.

---

## 12. Testing Status

| Part | Status |
|---|---|
| `collect.py` logic (grouping, de-duplication, phone validation, sending with token, skip already-sent) | Tested with mocked data |
| n8n Code node scripts | Tested with Node.js and mocked n8n inputs |
| Database schema and status-protection trigger | Tested on PostgreSQL 16 |
| `run-daily.sh` | Tested with a stub SSH and Python |
| `run-daily.ps1` | Not yet run on Windows |
| Live collection from Facebook / Meta Ad Library | **Not yet tested** — Installation Guide B4 is the first live test |
| n8n node settings in Section 5 | Written from the n8n documentation; confirm in your n8n version |

## 13. Related Documents

- [Installation Guide](lead-generation-installation-guide.md)
- [Facebook Business Lead Generation System](facebook-lead-generation-system.md)
- [Client Acquisition & Lead Generation Playbook](../03-client-acquisition-playbook.md)
- [Business Decisions Log](../decisions/business-decisions.md)
