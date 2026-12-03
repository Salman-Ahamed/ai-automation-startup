# Lead Generation Tools — Step-by-Step Installation Guide

**Project:** AI Automation Startup  
**Document Type:** Installation Guide  
**Document Version:** 2.0  
**Document Status:** Draft for Review  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Responsible Role:** Lead Generation Owner  
**Related Specification:** [Facebook Business Lead Generation System](facebook-lead-generation-system.md)  
**Related Decision:** [D-012](../decisions/business-decisions.md) — AI on the PC, minimal VPS  
**Next Document:** [Integration Guide](lead-generation-integration-guide.md)

---

## 0. Before You Start

### 0.1 What Gets Installed Where

The heavy work (collection and AI) runs on the PC. The VPS already runs production projects, so it only gets one small, capped PostgreSQL container. n8n is the instance that already runs on the VPS.

| Tool | Where | Why There |
|---|---|---|
| Ollama + `gemma4:26b` | PC | The PC has a GPU; on the VPS it would need 10+ GB RAM and about a minute per lead |
| Python 3.12 + collector (`collect.py`) | PC | Home internet connections are blocked less often than VPS addresses |
| MetaAdsCollector, facebook-pages-scraper, phonenumbers | PC | Used by `collect.py` |
| AI classifier (`classify.py`) | PC | Next to Ollama; it calls n8n, so nothing on the PC is opened to the internet |
| NocoDB (Docker Desktop) | PC | Lead review screen; reaches the database through an SSH tunnel |
| PostgreSQL 16 (`leadgen-postgres`) | VPS (new container) | Stores leads safely even when the PC is off; capped at 1 GB RAM and 1 CPU |
| n8n | VPS (already running) | Receives leads, filters, scores, hands out AI work, saves results |
| Crawl4AI (optional, Phase 2) | PC | Checks business websites |
| Playwright + Camoufox (optional, fallback) | PC | Only if MetaAdsCollector stops working |

Not installed any more: PostgreSQL for n8n, a second n8n, Ollama on the VPS, NocoDB on the VPS (all part of version 1.0 of this guide).

### 0.2 What You Need

| Item | Minimum | Notes |
|---|---|---|
| PC | Windows 10/11 with a GPU that already runs Gemma 4 well (`gemma4:26b` is about 18 GB) | macOS/Linux also work; commands differ slightly |
| VPS | Docker and Docker Compose already installed, n8n already running with an HTTPS domain | About 1 GB free RAM and 1 GB free disk |
| VPS access | SSH user with `sudo` or Docker rights | |
| Time | About 2 hours the first time | |

### 0.3 How to Read This Guide

- Lines in grey boxes are commands. Copy them exactly.
- `YOUR_USER@YOUR_VPS_IP` is your SSH login; `n8n.YOUR_DOMAIN` is your n8n domain; `N8N_CONTAINER` is the name of the n8n container on the VPS.
- After most steps there is a **Check** line. Do not move on until the check passes.
- **Do Part A first and completely.** If the Facebook test or the AI test fails, there is no reason to touch the VPS.

---

## Part A — PC Setup and Proof (Week 1)

All commands are Windows PowerShell.

### A1. Install the AI Model

`gemma4` is published in the sizes e2b, e4b, 12b, 26b and 31b ([Ollama library](https://ollama.com/library/gemma4)).

```powershell
ollama list
ollama pull gemma4:26b
ollama run gemma4:26b "এই বিজ্ঞাপনটা কোন পণ্যের? অর্ডার করতে ইনবক্স করুন, অরিজিনাল কোরিয়ান স্কিনকেয়ার"
```

| Model | Download | Role |
|---|---|---|
| `gemma4:26b` | ~18 GB | Default. Mixture-of-Experts: only about 3.8B parameters work per token, so it is fast |
| `gemma4:31b` | ~20 GB | Use if 26b makes too many mistakes (slower) |
| `gemma4:e4b` | ~10 GB | Comparison and fallback for a weaker GPU |

**Check:** the answer mentions skincare or cosmetics.

Ollama must stay on `localhost:11434`. Do not set `OLLAMA_HOST=0.0.0.0`; nothing outside the PC needs to reach it.

### A2. Install Python, Git, and the Project

1. Install Python 3.12 or newer from https://www.python.org/downloads/ and **tick "Add python.exe to PATH"**.
2. Install Git from https://git-scm.com/download/win with the default options.
3. Download the project and install the Python tools:

```powershell
cd ~
git clone https://github.com/Salman-Ahamed/ai-automation-startup.git
cd ai-automation-startup\tools\lead-generation\collector
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

If PowerShell refuses to run `Activate.ps1`, run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Check:** the prompt starts with `(.venv)` and `meta-ads-collector --help` prints a help screen.

> Every time you open a new terminal, go to the `collector` folder and run `.\.venv\Scripts\Activate.ps1` again.

### A3. Test MetaAdsCollector (the Most Important Test)

```powershell
meta-ads-collector -q "cosmetics" -c BD -s active -n 20 --report -o test_ads.json
```

**Check:** the report says ads were collected, and `test_ads.json` contains Bangladeshi page names under `"page"` and ad text under `"creatives"` → `"body"`. Write down which of these fields are filled: `page.id`, `page.name`, `page.likes`, `creatives[].cta_type`, `creatives[].link_url`, `delivery_start_time`.

If the file is empty or there is an error, run the command again with `-v` and save the output. An empty result does not prove there are no ads (see Part E).

### A4. Test the Page Details Scraper and Phone Validation

```powershell
python -c "from facebook_page_scraper import FacebookPageScraper as F; print(F.PageInfo('https://www.facebook.com/pizzaburgbd'))"
python -c "import phonenumbers as p; n=p.parse('01712-345678','BD'); print(p.is_valid_number(n), p.format_number(n, p.PhoneNumberFormat.E164))"
```

**Check:** the first command shows fields like `page_name`, `page_phone`, `page_category`; the second prints `True +8801712345678`. If you get `None`, Facebook may be showing a login wall; try again later and **never** log in with a personal account to work around it.

### A5. Test the AI on Real Ads

`classify.py --test` talks only to the local Ollama; n8n is not needed yet.

```powershell
python classify.py --test "অরিজিনাল কোরিয়ান স্কিনকেয়ার। অর্ডার করতে ইনবক্স করুন।"
```

**Check:** the JSON shows `"ai_niche": "cosmetics"` and `"auto_status": "Qualified"`, and the last line shows how many seconds it took.

Then take **30 real ad texts** from `test_ads.json` (Bangla, English, Banglish, and a few suspicious ones) and run them with `gemma4:26b` and with `gemma4:e4b` (change `OLLAMA_MODEL` in `.env`). Record how many answers were right and the average time.

### A6. Week 1 Exit Criteria

- [ ] MetaAdsCollector returns Bangladeshi pages (A3)
- [ ] At least half of the pages return a phone number or category (A4)
- [ ] The model is right on at least 27 of 30 ads, under 30 seconds each (A5)

If a box stays empty, stop here: use the browser fallback (Part D) for collection, or try `gemma4:31b` / adjust the prompt for the AI. Record the result in the [Business Decisions Log](../decisions/business-decisions.md) (review condition of D-011).

### A7. Create an SSH Key (for the Tunnel and Backups)

Skip this if you already log in to the VPS with a key.

```powershell
ssh-keygen -t ed25519
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh YOUR_USER@YOUR_VPS_IP "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

**Check:** `ssh YOUR_USER@YOUR_VPS_IP` logs in without asking for the VPS password.

---

## Part B — VPS Setup (One Container, Production Untouched)

### B1. Look Before Changing Anything

```bash
ssh YOUR_USER@YOUR_VPS_IP
free -h && df -h /
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
ss -tlnp | grep ':5433' || echo "5433 free"
```

Write down the name of the n8n container (`N8N_CONTAINER` below). If port 5433 is in use, change `127.0.0.1:5433` in `docker-compose.yml` to another port such as 5434, and use that port everywhere in these guides. If n8n does not run in Docker, note that too (see B4).

### B2. Download the Project and Create the Secret Settings

```bash
sudo mkdir -p /opt/leadgen && sudo chown "$USER" /opt/leadgen
git clone --depth 1 https://github.com/Salman-Ahamed/ai-automation-startup.git /opt/leadgen/repo
cd /opt/leadgen/repo/tools/lead-generation/vps
cp .env.example .env
echo "ADMIN: $(openssl rand -hex 24)"
echo "APP:   $(openssl rand -hex 24)"
nano .env
chmod 600 .env
```

In `nano`, replace the two `change-me` values with the two printed values. Save with `Ctrl+O`, `Enter`, `Ctrl+X`. Store both passwords in your password manager.

| User | Used By | Rights |
|---|---|---|
| `leadgen_admin` | Backups and maintenance only | Owner of the database |
| `leadgen_app` | n8n and NocoDB | Read, insert, update and delete rows; cannot drop tables or change the trigger |

### B3. Start PostgreSQL

```bash
docker compose up -d
sleep 15 && docker compose ps
docker stats --no-stream leadgen-postgres
source .env
docker exec -e PGPASSWORD="$LEADS_APP_PASSWORD" leadgen-postgres psql -h 127.0.0.1 -U "$LEADS_APP_USER" -d leads -c '\dt'
```

**Check:** the status is `healthy`; memory use is far below the 1 GiB limit (usually around 100 MB); `\dt` lists `leads` and `do_not_contact`.

> The `init` scripts run only the first time, when the data volume is empty. To start again from zero, run `docker compose down -v` **in this folder only** (this deletes all leads).

### B4. Connect the Existing n8n to the Database

Right away, without restarting n8n:

```bash
docker network connect leadgen-net N8N_CONTAINER
docker exec N8N_CONTAINER sh -c 'nc -zv leadgen-postgres 5432; echo done'
```

**Check:** the output says the port is open (not "bad address").

`docker network connect` is lost when the n8n container is recreated (for example after an update). To make it permanent, add this to **n8n's own** compose file and apply it at a quiet time with `docker compose up -d n8n` (a restart of a few seconds):

```yaml
services:
  n8n:
    # ...everything else unchanged
    networks:
      - default        # keep the network n8n already uses
      - leadgen-net

networks:
  leadgen-net:
    external: true
```

If the n8n service already has a `networks:` list, keep it and only add `leadgen-net`. If n8n does not run in Docker, skip this step: n8n reaches the database at host `127.0.0.1`, port `5433`.

### B5. Confirm Nothing Is Exposed to the Internet

```bash
ss -tlnp | grep 5433
```

**Check:** the line starts with `127.0.0.1:5433`. If you see `0.0.0.0:5433`, stop and fix the `ports` line: Docker publishes ports past `ufw`, so a public port would be reachable from the internet.

---

## Part C — NocoDB on the PC

### C1. Install Docker Desktop and Start NocoDB

Install Docker Desktop from https://www.docker.com/products/docker-desktop/, then:

```powershell
docker run -d --name nocodb --restart unless-stopped -p 127.0.0.1:8080:8080 -v nocodb_data:/usr/app/data nocodb/nocodb:latest
```

### C2. Open the SSH Tunnel

Run this in a separate PowerShell window and leave it open while you use NocoDB:

```powershell
ssh -N -L 5433:127.0.0.1:5433 YOUR_USER@YOUR_VPS_IP
```

The window looks idle; that is correct. Press `Ctrl+C` to close the tunnel.

### C3. Create the NocoDB Account

Open http://localhost:8080 and sign up (the account exists only on your PC). Connecting NocoDB to the leads database is covered in the [Integration Guide](lead-generation-integration-guide.md), Step 6.

Another team member who wants to review leads repeats Part C on their own PC with their own SSH key.

---

## Part D — Optional Tools

### D1. Crawl4AI (Phase 2: Website Check)

```powershell
pip install -U crawl4ai
crawl4ai-setup
crawl4ai-doctor
```

### D2. Playwright and Camoufox (Fallback Only)

Install only if MetaAdsCollector stops working and we need a browser-based collector.

```powershell
pip install playwright "camoufox[geoip]"
playwright install chromium
python -m camoufox fetch
```

---

## Part E — Troubleshooting

| Problem | Likely Cause | What to Do |
|---|---|---|
| `classify.py`: "Ollama is not reachable" | Ollama app not running | Start Ollama; `ollama list` |
| `classify.py`: "Model ... is not pulled" | Name mismatch | `OLLAMA_MODEL` must match a name in `ollama list` exactly |
| More than a minute per lead | Model not fully on the GPU | `ollama ps` should show 100% GPU; close other GPU apps or use `gemma4:e4b` |
| `meta-ads-collector` returns 0 ads | Rate limit, Meta change, or no matching ads | Wait, retry with `-v`, try another keyword; `pip install -U meta-ads-collector` |
| Page scraper returns `None` | Login wall or page layout change | Retry later; `pip install -U facebook-pages-scraper`; never log in with a personal account |
| PowerShell: "running scripts is disabled" | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once |
| `leadgen-postgres` keeps restarting | Wrong `.env` values | `docker compose logs leadgen-postgres` |
| `\dt` shows no tables | `init` scripts did not run | `docker compose down -v` then `docker compose up -d` (deletes data) |
| n8n: "getaddrinfo ENOTFOUND leadgen-postgres" | n8n not on `leadgen-net` | Step B4; make it permanent in n8n's compose file |
| "password authentication failed" after editing `.env` | The password is set only when the volume is created | Change it in the database: `ALTER ROLE leadgen_app PASSWORD '...'` as `leadgen_admin` |
| NocoDB cannot connect | Tunnel closed or wrong host | Keep the C2 window open; host `host.docker.internal`, port `5433` |
| `bind: address already in use` for the tunnel | Port 5433 used on the PC | Use `-L 15433:127.0.0.1:5433` and port `15433` in NocoDB |

---

## Part F — Updates and Backups

### F1. Update the VPS Container (Monthly)

```bash
cd /opt/leadgen/repo/tools/lead-generation/vps
docker compose pull
docker compose up -d
```

The image is pinned to `postgres:16`, so this never jumps to a new major version.

### F2. Update the PC Tools

```powershell
pip install -U -r requirements.txt      # weekly, or when collection breaks
ollama pull gemma4:26b                   # monthly
docker pull nocodb/nocodb:latest         # monthly, then recreate the container
```

### F3. Back Up the Leads Database (Weekly)

```bash
cd /opt/leadgen/repo/tools/lead-generation/vps && source .env
docker exec leadgen-postgres pg_dump -U "$POSTGRES_ADMIN_USER" -Fc leads > ~/leads_$(date +%F).dump
```

Copy it to the PC with `scp YOUR_USER@YOUR_VPS_IP:~/leads_*.dump .`. Restore with `pg_restore -d leads`. Keep at most 8 weeks of dumps (disk space and data protection).

---

## Installation Checklist

- [ ] A1: `gemma4:26b` pulled and answering
- [ ] A2: Python 3.11+ and the collector tools installed in `.venv`, `.env` created
- [ ] A3–A6: Week 1 exit criteria met and recorded
- [ ] A7: SSH key login works
- [ ] B1–B3: `leadgen-postgres` healthy, tables exist, two passwords saved
- [ ] B4: n8n reaches `leadgen-postgres` (and the network is permanent in n8n's compose file)
- [ ] B5: Port 5433 only on `127.0.0.1`
- [ ] C1–C3: NocoDB running on the PC, tunnel works

When every box is ticked, continue with the [Integration Guide](lead-generation-integration-guide.md).
