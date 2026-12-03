"""Local AI classifier (Layer 3).

Runs on the PC, next to Ollama. The VPS never calls the PC: the PC asks n8n for
work and sends the answers back, so nothing on the PC is opened to the internet.

  1. GET  N8N_AI_QUEUE_URL   -> leads with auto_status = Researching that the AI has not checked
  2. Ask the local Ollama model (OLLAMA_URL, OLLAMA_MODEL) to classify each lead's ad text
  3. POST N8N_AI_RESULT_URL  -> niche, is_seller, suspicious, reason, auto_status
  4. Repeat until the queue is empty or AI_MAX_PER_RUN is reached, then unload the model

Usage:
  python classify.py              # classify and send results
  python classify.py --dry-run    # classify, print results, send nothing
  python classify.py --test "অরিজিনাল কোরিয়ান স্কিনকেয়ার। অর্ডার করতে ইনবক্স করুন।"
                                  # classify one text only (no n8n needed)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent

SYSTEM_PROMPT = " ".join([
    "You classify Bangladeshi Facebook business pages from their ad text.",
    "The text may be Bangla, English or Banglish. Answer only with the JSON requested.",
    "niche: one or two English words such as fashion, cosmetics, gadgets, food, home decor, education, services, other.",
    "is_seller: true only if the page sells its own products or services to customers.",
    "suspicious: true if the ad looks like a scam, gambling, adult content, fake investment,",
    "or a reseller of ad accounts or followers.",
    "reason: one short English sentence.",
])

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "niche": {"type": "string"},
        "is_seller": {"type": "boolean"},
        "suspicious": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["niche", "is_seller", "suspicious", "reason"],
}


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def http_json(url: str, method: str = "GET", body: dict | None = None,
              headers: dict | None = None, timeout: float = 30):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", **(headers or {}),
    })
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
        return json.loads(raw) if raw.strip() else None


# ---------------------------------------------------------------- Ollama

def check_ollama(ollama_url: str, model: str) -> None:
    try:
        tags = http_json(f"{ollama_url}/api/tags", timeout=10) or {}
    except (urllib.error.URLError, OSError) as exc:
        sys.exit(f"Ollama is not reachable at {ollama_url} ({exc}). Start the Ollama app first.")
    names = {m.get("name") for m in tags.get("models", [])}
    if model not in names and f"{model}:latest" not in names:
        sys.exit(f"Model '{model}' is not pulled. Run:  ollama pull {model}\nInstalled: {sorted(n for n in names if n)}")


def ask_model(ollama_url: str, model: str, lead: dict, timeout: float) -> dict:
    user = "\n".join([
        f"Page name: {lead.get('page_name') or ''}",
        f"Category: {lead.get('category') or ''}",
        "Ad text:",
        (lead.get("sample_ad_text") or "")[:2000],
    ])
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "options": {"temperature": 0},
        "format": ANSWER_SCHEMA,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
    }
    answer = http_json(f"{ollama_url}/api/chat", "POST", body, timeout=timeout) or {}
    try:
        return json.loads(answer["message"]["content"])
    except (KeyError, TypeError, json.JSONDecodeError):
        return {}


def unload_model(ollama_url: str, model: str) -> None:
    """Free the GPU / RAM as soon as the run is over."""
    try:
        http_json(f"{ollama_url}/api/generate", "POST", {"model": model, "keep_alive": 0}, timeout=30)
    except (urllib.error.URLError, OSError):
        pass


def to_result(page_id: str, model: str, answer: dict) -> dict:
    """Same rules as the old n8n node parse-ai-result.js."""
    is_seller = answer.get("is_seller") if isinstance(answer.get("is_seller"), bool) else None
    suspicious = answer.get("suspicious") if isinstance(answer.get("suspicious"), bool) else None
    status = "Researching"                      # AI answer missing or unclear -> human checks it
    if suspicious is True or is_seller is False:
        status = "Disqualified"
    elif suspicious is False and is_seller is True:
        status = "Qualified"
    return {
        "page_id": page_id,
        "ai_niche": answer.get("niche"),
        "ai_is_seller": is_seller,
        "ai_suspicious": suspicious,
        "ai_reason": answer.get("reason") or "AI response could not be read",
        "ai_model": model,
        "auto_status": status,
    }


# ---------------------------------------------------------------- main

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Print results instead of sending them")
    parser.add_argument("--test", metavar="AD_TEXT", help="Classify one ad text and exit")
    args = parser.parse_args()

    env = load_env(HERE / ".env")
    ollama_url = env.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = env.get("OLLAMA_MODEL", "gemma4:26b")
    timeout = float(env.get("OLLAMA_TIMEOUT", "300"))
    queue_url = env.get("N8N_AI_QUEUE_URL", "")
    result_url = env.get("N8N_AI_RESULT_URL", "")
    token = env.get("LEAD_TOKEN", "")
    max_per_run = int(env.get("AI_MAX_PER_RUN", "200"))

    check_ollama(ollama_url, model)

    if args.test:
        started = time.time()
        answer = ask_model(ollama_url, model, {"page_name": "Test page", "sample_ad_text": args.test}, timeout)
        print(json.dumps(to_result("test", model, answer), ensure_ascii=False, indent=2))
        log(f"Answered in {time.time() - started:.1f} s")
        return

    if not queue_url or not result_url or not token:
        sys.exit("N8N_AI_QUEUE_URL, N8N_AI_RESULT_URL and LEAD_TOKEN must be set in collector/.env")
    auth = {"X-Lead-Token": token}

    done = failed = 0
    seen: set[str] = set()
    try:
        while done < max_per_run:
            try:
                batch = http_json(queue_url, headers=auth, timeout=60)
            except (urllib.error.URLError, OSError) as exc:
                sys.exit(f"Could not get the AI queue from n8n ({exc}). Is the workflow active?")
            if isinstance(batch, dict):
                batch = [batch]
            leads = [b for b in (batch or []) if isinstance(b, dict) and b.get("page_id")]
            new = [lead for lead in leads if str(lead["page_id"]) not in seen]
            if not new:
                if leads:
                    log("n8n returned only leads already handled in this run. Check the 'Save AI Result' node.")
                break

            for lead in new:
                page_id = str(lead["page_id"])
                seen.add(page_id)
                started = time.time()
                try:
                    answer = ask_model(ollama_url, model, lead, timeout)
                except (urllib.error.URLError, OSError) as exc:
                    log(f"  Ollama failed for {lead.get('page_name')}: {exc}")
                    answer = {}
                result = to_result(page_id, model, answer)
                if args.dry_run:
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                else:
                    try:
                        http_json(result_url, "POST", result, headers=auth, timeout=30)
                    except (urllib.error.URLError, OSError) as exc:
                        failed += 1
                        log(f"  Could not send result for {page_id}: {exc}")
                        if failed >= 3:
                            sys.exit("Stopped after 3 failed sends. Check n8n and LEAD_TOKEN.")
                        continue
                done += 1
                log(f"  {result['auto_status']:<12} {lead.get('page_name')} ({time.time() - started:.1f} s)")
                if done >= max_per_run:
                    break
            if args.dry_run:
                break   # dry run does not save, so the same leads would come back
    finally:
        unload_model(ollama_url, model)

    log(f"Done. Classified {done}, failed sends {failed}.")


if __name__ == "__main__":
    main()
