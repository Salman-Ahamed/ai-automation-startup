# Lead Generation Tools — Step-by-Step Installation Guide

**Project:** AI Automation Startup  
**Document Type:** Installation Guide  
**Document Version:** 1.0  
**Document Status:** Draft for Review  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Responsible Role:** Lead Generation Owner  
**Related Specification:** [Facebook Business Lead Generation System](facebook-lead-generation-system.md)  
**Next Document:** [Integration Guide](lead-generation-integration-guide.md)

---

## 0. Before You Start

### 0.1 What Gets Installed Where

| Tool | Where | Why There |
|---|---|---|
| Docker + Docker Compose | VPS | Runs all server tools with one command |
| PostgreSQL | VPS (Docker) | Stores leads and n8n's own data |
| n8n | VPS (Docker) | Receives leads, filters, scores, calls the AI |
| Ollama + AI model | VPS (Docker) | Classifies ad text, free and private |
| NocoDB | VPS (Docker) | Spreadsheet-like screen for checking leads |
| Python 3.12 | Local computer | Runs the collector |
| MetaAdsCollector | Local computer | Collects ads from the Meta Ad Library |
| facebook-pages-scraper | Local computer | Reads public page contact details |
| phonenumbers | Local computer | Validates Bangladeshi phone numbers |
| Crawl4AI (optional, Phase 2) | VPS or local | Checks business websites |
| Playwright + Camoufox (optional, fallback) | Local computer | Only if MetaAdsCollector stops working |

Collection runs on the local computer because home internet connections are blocked less often than VPS addresses.

### 0.2 What You Need

| Item | Minimum | Notes |
|---|---|---|
| VPS operating system | Ubuntu 22.04 or 24.04 | Other Linux systems work, but commands may differ |
| VPS RAM | 8 GB | 16 GB lets you use the better AI model (see Section A8) |
| VPS disk | 30 GB free | The AI model alone takes several GB |
| VPS access | The IP address and root (or sudo) password or SSH key | From your VPS provider's panel |
| Local computer | Windows 10/11, macOS, or Linux | Any normal laptop works |
| Time | About 2 hours the first time | |

### 0.3 How to Read This Guide

- Lines in grey boxes are commands. Copy them exactly.
- `YOUR_VPS_IP` means the IP address of your VPS. Replace it everywhere.
- After most steps there is a **Check** line. Do not move on until the check passes.
- If something fails, look at Section E (Troubleshooting) first.

---

## Part A — VPS Setup

### A1. Connect to the VPS

**Windows:** open **PowerShell** (press Start, type `PowerShell`, press Enter).  
**macOS / Linux:** open **Terminal**.

```bash
ssh root@YOUR_VPS_IP
```

The first time, type `yes` when asked about the fingerprint, then enter the password.

**Check:** the prompt changes to something like `root@your-server:~#`.

### A2. Update the System and Turn On the Firewall

```bash
apt update && apt upgrade -y
apt install -y git curl openssl ufw
ufw allow OpenSSH
ufw --force enable
ufw status
```

**Check:** `ufw status` shows `Status: active` and `OpenSSH ALLOW`.

We open **only** SSH. Every other tool is reached through an SSH tunnel (Part C), so nothing else is exposed to the internet.

### A3. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
docker --version
docker compose version
docker run --rm hello-world
```

**Check:** the last command prints `Hello from Docker!`.

> Docker publishes ports directly through the system's firewall rules, which can bypass `ufw`. That is why our `docker-compose.yml` binds every port to `127.0.0.1` only. Never change those lines to `0.0.0.0` or remove the `127.0.0.1:` part.

### A4. Download the Project Files

```bash
cd /opt
git clone https://github.com/Salman-Ahamed/ai-automation-startup.git
cd /opt/ai-automation-startup/tools/lead-generation/vps
ls
```

**Check:** you see `docker-compose.yml`, `.env.example` (shown with `ls -a`), and the `init` folder.

If the repository is private, Git will ask for your GitHub username and a personal access token instead of a password.

### A5. Create the Secret Settings File

```bash
cp .env.example .env
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"
echo "N8N_ENCRYPTION_KEY=$(openssl rand -hex 32)"
nano .env
```

1. The two `echo` lines print two random values.
2. In `nano`, replace `change-me` on each line with the matching value.
3. Save: press `Ctrl+O`, then `Enter`, then `Ctrl+X`.

```bash
chmod 600 .env
cat .env
```

**Check:** `.env` contains your real values and no `change-me`.

> Store a copy of `N8N_ENCRYPTION_KEY` in your password manager. If it is lost, n8n cannot read its saved credentials.

### A6. Start PostgreSQL

```bash
docker compose up -d postgres
docker compose ps
```

Wait about 15 seconds, then check that the leads database and tables were created:

```bash
docker compose exec postgres psql -U leadgen -d leads -c '\dt'
```

**Check:** the list shows `leads` and `do_not_contact`.

If you changed `POSTGRES_USER` in `.env`, use that name instead of `leadgen` in every command.

> The `init` script runs only the first time, when the database volume is empty. If you need to start again from zero: `docker compose down -v` (this deletes all data).

### A7. Start n8n

```bash
docker compose up -d n8n
docker compose logs -f n8n
```

Wait for a line saying the editor is accessible, then press `Ctrl+C` to stop watching the logs (n8n keeps running).

**Check:** `docker compose ps` shows `n8n` as `running` (or `Up`).

### A8. Start Ollama and Download the AI Model

```bash
docker compose up -d ollama
free -h
```

Choose the model from the **total** RAM shown by `free -h`. Sizes are approximate; other tools also need memory.

| VPS Total RAM | Model to Pull | Notes |
|---|---|---|
| 16 GB or more | `qwen3:8b` | Recommended |
| 8–15 GB | `qwen3:4b` | Smaller, less accurate |
| Less than 8 GB | Skip the AI layer for now | Rely on rules and the human check |

```bash
docker compose exec ollama ollama pull qwen3:8b
docker compose exec ollama ollama list
```

Test it:

```bash
curl -s http://127.0.0.1:11434/api/chat -d '{
  "model": "qwen3:8b", "stream": false, "think": false,
  "messages": [{"role": "user", "content": "এই বিজ্ঞাপনটা কোন পণ্যের? অর্ডার করতে ইনবক্স করুন, অরিজিনাল কোরিয়ান স্কিনকেয়ার"}]
}'
```

**Check:** you get a JSON answer that mentions skincare or cosmetics. On a CPU-only VPS the first answer can take a minute.

If you pulled a different model, use its name here and later in `tools/lead-generation/n8n/build-ollama-request.js`.

> **Test the model before trusting it.** Run 20–50 real ad texts (Bangla, English, Banglish) and check the answers by hand. If the 4b model makes too many mistakes, run the AI step on a stronger machine or rely on the human check.

### A9. Start NocoDB

```bash
docker compose up -d nocodb
docker compose ps
```

**Check:** all four services (`postgres`, `n8n`, `ollama`, `nocodb`) are running.

### A10. Confirm Nothing Is Exposed to the Internet

```bash
ss -tlnp | grep -E '5678|8080|11434|5432'
```

**Check:** every line starts with `127.0.0.1:` (or shows no public address). Port `5432` should not appear at all, because PostgreSQL is only reachable inside Docker.

You can now log out of the VPS with `exit`.

---

## Part B — Local Computer Setup

### B1. Install Python 3.12

The page scraper needs Python 3.11 or newer.

**Windows**

1. Open https://www.python.org/downloads/ and download the latest Python 3.12 (or newer) installer.
2. Run it. On the first screen, **tick "Add python.exe to PATH"**, then click **Install Now**.
3. Close and reopen PowerShell, then run:

```powershell
python --version
```

**macOS**

```bash
brew install python@3.12      # if you use Homebrew
python3 --version
```

(Without Homebrew, use the installer from python.org.)

**Linux (Ubuntu)**

```bash
sudo apt install -y python3 python3-venv python3-pip
python3 --version
```

**Check:** the version is 3.11 or higher.

In the rest of this guide, Windows users type `python` and macOS/Linux users type `python3`.

### B2. Install Git and Download the Project

**Windows:** download Git from https://git-scm.com/download/win and install with the default options.  
**macOS:** `xcode-select --install`  
**Linux:** `sudo apt install -y git`

```bash
cd ~
git clone https://github.com/Salman-Ahamed/ai-automation-startup.git
cd ai-automation-startup/tools/lead-generation/collector
```

### B3. Create a Virtual Environment and Install the Python Tools

A virtual environment keeps these tools separate from the rest of your computer.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell refuses to run `Activate.ps1`, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

**Check:** the prompt now starts with `(.venv)`, and this prints a help screen:

```bash
meta-ads-collector --help
```

> Every time you open a new terminal, go to the `collector` folder and activate the environment again (the `Activate.ps1` or `source` line).

### B4. Test MetaAdsCollector (the Most Important Test)

This is the Week 1 test from the specification. It decides whether the whole plan works.

```bash
meta-ads-collector -q "cosmetics" -c BD -s active -n 20 --report -o test_ads.json
```

**Check:**

1. The report says ads were collected.
2. Open `test_ads.json` in any text editor. You should see Bangladeshi page names under `"page"`, and ad text under `"creatives"` → `"body"`.

Write down which of these fields are filled: `page.id`, `page.name`, `page.likes`, `creatives[].cta_type`, `creatives[].link_url`, `delivery_start_time`.

If the file is empty or there is an error, run the same command again with `-v` at the end and save the output. An empty result does not prove there are no ads. See Section E.

### B5. Test the Page Details Scraper

The package's own documentation uses this public Bangladeshi page as its example:

**Windows**

```powershell
python -c "from facebook_page_scraper import FacebookPageScraper as F; print(F.PageInfo('https://www.facebook.com/pizzaburgbd'))"
```

**macOS / Linux**

```bash
python3 -c "from facebook_page_scraper import FacebookPageScraper as F; print(F.PageInfo('https://www.facebook.com/pizzaburgbd'))"
```

**Check:** you see fields like `page_name`, `page_phone`, `page_email`, `page_category`. If you get `None`, Facebook may be showing a login wall to your connection. Try again later; do **not** log in with your personal account to work around it.

### B6. Test Phone Validation

```bash
python -c "import phonenumbers as p; n=p.parse('01712-345678','BD'); print(p.is_valid_number(n), p.format_number(n, p.PhoneNumberFormat.E164))"
```

**Check:** it prints `True +8801712345678`.

### B7. Create an SSH Key (So the Collector Can Run Without a Password)

**Windows (PowerShell)**

```powershell
ssh-keygen -t ed25519
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh root@YOUR_VPS_IP "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

**macOS / Linux**

```bash
ssh-keygen -t ed25519
ssh-copy-id root@YOUR_VPS_IP
```

Press `Enter` to accept the default file. You may set a passphrase.

**Check:** `ssh root@YOUR_VPS_IP` now logs in without asking for the VPS password.

---

## Part C — First Login Through the SSH Tunnel

The SSH tunnel makes the VPS tools appear on your own computer at `localhost`, without opening them to the internet.

### C1. Open the Tunnel

Run this on your **local computer** and leave the window open:

```bash
ssh -N -L 5678:127.0.0.1:5678 -L 8080:127.0.0.1:8080 root@YOUR_VPS_IP
```

The window will look like it is doing nothing. That is correct: the tunnel is open while it stays open. Press `Ctrl+C` to close it.

### C2. Create the n8n Owner Account

1. Open http://localhost:5678 in your browser.
2. Fill in the owner account form (email, name, password). Save the password in your password manager.
3. Skip the optional survey.

**Check:** you see the empty n8n workflow screen.

### C3. Create the NocoDB Account

1. Open http://localhost:8080.
2. Sign up with an email and password (this account exists only on your VPS).

**Check:** you see the NocoDB dashboard.

Connecting n8n and NocoDB to the leads database is covered in the [Integration Guide](lead-generation-integration-guide.md).

---

## Part D — Optional Tools

Install these only when needed.

### D1. Crawl4AI (Phase 2: Website Check)

Used later to check whether a lead's website already has a chatbot. Not needed for the first version.

**On the VPS (Docker):**

```bash
cd /opt/ai-automation-startup/tools/lead-generation/vps
export CRAWL4AI_API_TOKEN="$(openssl rand -hex 32)"
echo "$CRAWL4AI_API_TOKEN"     # save this value
docker run -d --name crawl4ai --restart unless-stopped \
  -p 127.0.0.1:11235:11235 --shm-size=1g \
  -e CRAWL4AI_API_TOKEN="$CRAWL4AI_API_TOKEN" \
  unclecode/crawl4ai:latest
curl -s http://127.0.0.1:11235/health
```

**Check:** the health call answers. Keep the `127.0.0.1:` part so it is not public.

**Or on the local computer (Python):**

```bash
pip install -U crawl4ai
crawl4ai-setup
crawl4ai-doctor
```

### D2. Playwright and Camoufox (Fallback Only)

Install only if MetaAdsCollector stops working and we need a browser-based collector.

```bash
pip install playwright "camoufox[geoip]"
playwright install chromium
python -m camoufox fetch
```

---

## Part E — Troubleshooting

| Problem | Likely Cause | What to Do |
|---|---|---|
| `ssh: connect to host ... port 22: Connection refused` | Wrong IP, or SSH not allowed | Check the IP in the VPS panel; make sure Step A2 ran `ufw allow OpenSSH` |
| `docker: command not found` | Docker install failed | Run Step A3 again and read the error |
| `\dt` shows no tables | The `init` script did not run | Run `docker compose down -v` then `docker compose up -d postgres` (deletes data) |
| n8n keeps restarting | Wrong database password or encryption key | `docker compose logs n8n`; compare `.env` values |
| Ollama answer is very slow | CPU-only VPS, large model | Use `qwen3:4b`, or process fewer leads at a time |
| `ollama pull` fails with "no space" | Disk full | `df -h`; free space or use a smaller model |
| http://localhost:5678 does not open | Tunnel not running | Open the tunnel (Step C1) and keep the window open |
| `bind: address already in use` when opening the tunnel | Something on your computer already uses port 5678 or 8080 | Use other local ports, for example `-L 15678:127.0.0.1:5678`, then open http://localhost:15678 |
| `meta-ads-collector` returns 0 ads | Rate limit, Meta change, or no matching ads | Wait, retry with `-v`, try another keyword; check for a new version: `pip install -U meta-ads-collector` |
| Page scraper returns `None` | Login wall or page layout change | Retry later; `pip install -U facebook-pages-scraper`; never log in with a personal account |
| PowerShell: "running scripts is disabled" | Execution policy | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once |

---

## Part F — Updates and Backups

### F1. Update the Server Tools (Monthly)

```bash
cd /opt/ai-automation-startup/tools/lead-generation/vps
docker compose pull
docker compose up -d
```

### F2. Update the Python Tools (Weekly, or When Collection Breaks)

```bash
pip install -U -r requirements.txt
```

### F3. Back Up the Leads Database (Weekly)

```bash
cd /opt/ai-automation-startup/tools/lead-generation/vps
docker compose exec -T postgres pg_dump -U leadgen leads > ~/leads_backup_$(date +%F).sql
```

Copy the backup file to your own computer:

```bash
scp root@YOUR_VPS_IP:~/leads_backup_*.sql .
```

---

## Installation Checklist

- [ ] A1–A3: VPS reachable, firewall on, Docker works
- [ ] A4–A5: Project downloaded, `.env` filled with random secrets, encryption key saved
- [ ] A6: `leads` and `do_not_contact` tables exist
- [ ] A7–A9: n8n, Ollama (with model), and NocoDB running
- [ ] A10: No public ports except SSH
- [ ] B1–B3: Python 3.11+ and the collector tools installed in `.venv`
- [ ] B4: MetaAdsCollector returns Bangladeshi ads (record the fields)
- [ ] B5–B6: Page details and phone validation work
- [ ] B7: SSH key login works
- [ ] C1–C3: n8n and NocoDB accounts created through the tunnel

When every box is ticked, continue with the [Integration Guide](lead-generation-integration-guide.md).
