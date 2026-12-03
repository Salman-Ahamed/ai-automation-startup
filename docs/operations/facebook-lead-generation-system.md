# Facebook Business Lead Generation System

**Project:** AI Automation Startup  
**Document Type:** Operational Procedure & Technical Specification  
**Document Version:** 1.1  
**Document Status:** Draft for Review — Tools Not Yet Tested by Us  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Responsible Role:** Lead Generation Owner  
**Primary Objective:** Build a qualified list of Facebook-based businesses using only free, self-hosted tools.

---

## 1. Purpose

This document defines how we will find, verify, and prioritize businesses that sell primarily through Facebook (F-commerce), so that our outreach reaches businesses that can genuinely benefit from AI automation.

It turns Section 4.2 (Facebook) and Section 5 (Lead Research and Qualification) of the [Client Acquisition Playbook](../03-client-acquisition-playbook.md) into a repeatable, partly automated process.

Use this document when:

- Building or running the lead generation pipeline.
- Reviewing lead quality.
- Changing the tools, filters, or scoring rules.

## 2. Requirements and Constraints

| Requirement | Detail |
|---|---|
| Target customers | Businesses that run their sales or customer communication on Facebook, initially in Bangladesh |
| Cost | No payments to third-party tools, data vendors, or paid APIs |
| Hosting | Everything runs on our local machine or our own VPS |
| Lead quality | Leads must be accurate and relevant; wrong leads are worse than fewer leads |
| Tooling | Multiple tools may be combined if one tool is not enough |

### 2.1 Realistic Quality Target

No tool can guarantee 100% accurate leads. Our target is that **at least 85–90% of leads that pass all filters are confirmed as relevant** during the human check in Section 7.4. Every batch must be measured against this target.

## 3. Primary Data Source: Meta Ad Library

### 3.1 Why the Ad Library

A Facebook page that is currently paying for ads is:

- An active business.
- Spending money on marketing, so it has a budget.
- Likely receiving inquiries and orders through Messenger or WhatsApp, which is the workload our automation solves.

No other free source gives this combination of signals for F-commerce businesses. Google Maps is not suitable as the primary source because many F-commerce businesses have no physical shop.

### 3.2 Why Not the Official Ad Library API

The official Meta Ad Library API returns ordinary commercial ads only when they were delivered in the EU or UK. Commercial ads shown only in Bangladesh are not available through the API; Meta directs users to the public Ad Library website for those ads.

Source: [Meta Graph API `ads_archive` reference](https://developers.facebook.com/docs/graph-api/reference/ads_archive/).

Therefore, data must be collected from the public Ad Library website.

## 4. Selected Tool Stack

All tools below are free to self-host. Licence notes matter if we ever redistribute code.

| Layer | Tool | Runs On | Purpose | Licence |
|---|---|---|---|---|
| 1. Discovery | [MetaAdsCollector](https://pypi.org/project/meta-ads-collector/) | Local machine | Collect active ads and advertiser pages from the public Ad Library | MIT |
| 2. Browser fallback | Playwright + Camoufox | Local machine | Fallback collection if the library breaks | Open source |
| 3. Page details | A small open-source page-info scraper (e.g. [ssujitx/facebook-pages-scraper](https://github.com/ssujitx/facebook-pages-scraper)) | Local machine | Public phone, email, website, category | MIT |
| 4. Website check | Crawl4AI | Local machine or VPS | Check business websites for existing chatbots and contact pages | Open source |
| 5. Orchestration | n8n Community Edition (the instance already running) | VPS | Receive leads, score, hand out AI work, save results | Fair-code, free to self-host |
| 6. AI classification | Ollama with `gemma4:26b` (fallback `gemma4:31b` / `gemma4:e4b`), driven by `classify.py` | PC (GPU) | Read ad text, classify niche and business fit | Apache 2.0 |
| 7. Phone validation | Google libphonenumber (Python `phonenumbers`) + regex | Local machine | Validate Bangladeshi mobile numbers | Apache 2.0 |
| 8. Storage | PostgreSQL 16 (one capped container) | VPS | Lead database, pipeline status, contact history | Open source |
| 9. Review screen | NocoDB (Docker Desktop, SSH tunnel to the database) | PC | Human check, pipeline, follow-ups | Free to self-host |

### 4.1 Why Collection and AI Run on the PC

Residential internet connections are usually blocked less often than VPS (data-centre) IP addresses. The PC also has a GPU, while the VPS runs production projects and has none. The VPS therefore keeps only the lead database and the existing n8n ([D-012](../decisions/business-decisions.md)).

Every connection starts from the PC: the collector posts leads to the n8n webhook, and `classify.py` asks n8n for leads waiting for the AI and posts the answers back. The VPS never connects to the PC. All webhooks are protected with a secret header token.

### 4.2 Tools Evaluated and Rejected

| Tool | Reason for Rejection |
|---|---|
| Apify, Store Leads, BuiltWith, Apollo | Paid. Apollo also has poor coverage of small F-commerce businesses. |
| Official Meta Ad Library API | Does not return commercial ads delivered only in Bangladesh. |
| Google Maps scraper (as primary source) | Many F-commerce businesses have no physical location. May be added later for showroom-based businesses. |
| Scrapfly's open-source Facebook scraper | The code is open, but it requires Scrapfly's paid API key. |
| kevinzg/facebook-scraper | Largely unmaintained. |
| Firecrawl (self-hosted) | The self-hosted version does not include its anti-bot engine, so it is weak on Facebook. |
| Reacher / check-if-email-exists | Requires outbound port 25, which many VPS providers block. Email is also a weaker channel than phone or Messenger for F-commerce. Optional later. |

## 5. Pipeline Architecture

```
[PC]
  MetaAdsCollector (keyword + country = BD)
        |
  Page details scraper (public contact info)
  Phone validation (libphonenumber)
        |
        v  HTTPS webhook with secret token
[VPS]
  existing n8n
   ├─ Layer 1: hard filters
   ├─ Layer 2: rule-based score + priority
   └─ Save to PostgreSQL (upsert by page_id; trigger protects status)
        |
        v  AI queue (status Researching, score >= 60), pulled by the PC
[PC]
  classify.py + Ollama gemma4:26b  → Layer 3 → result posted back to n8n → PostgreSQL
        |
  NocoDB on the PC (SSH tunnel) → Human check (score >= 70 first) → Personal outreach
```

## 6. Data Collected per Lead

Collect only public business information that is needed for business communication.

| Field | Source |
|---|---|
| page_id (unique key) | Ad Library |
| Page name and page URL | Ad Library |
| Ad text, call-to-action type, landing link | Ad Library |
| Ad start date and number of active ads | Ad Library |
| Category, follower count | Page details |
| Public phone, email, website | Page details |
| Niche and fit classification | Ollama |
| Score and qualification status | n8n rules |
| Outreach status and history | Manual (CRM fields from the playbook, Section 6.1) |

The exact fields returned by MetaAdsCollector for Bangladeshi ads must be confirmed in the first test run (Section 10, Week 1).

## 7. Lead Qualification: Four Layers

### 7.1 Layer 1 — Hard Filters (All Must Pass)

- The ad is delivered in Bangladesh, and at least one ad was active in the last 30 days.
- The call-to-action is Send Message or WhatsApp, or the ad text asks customers to message or inbox to order.
- The page is not political, government, NGO, another agency, or a freelancer.
- The `page_id` is not already in the database and is not on the do-not-contact list.

### 7.2 Layer 2 — Rule-Based Score (Out of 100, No AI)

| Signal | Points |
|---|---|
| Several ads running at the same time (budget available) | 25 |
| Ads running for a long period (stable business) | 20 |
| Message-based call-to-action | 20 |
| Valid Bangladeshi phone number found | 15 |
| No website, or no chatbot on the website | 10 |
| Mid-sized page (not a tiny new page, not a large brand) | 10 |

Exact thresholds (for example, what counts as "long period" or "mid-sized") will be set after reviewing the first data batch.

### 7.3 Layer 3 — AI Classification (Score 60 and Above Only)

Ollama reads the ad text and returns structured JSON:

- Niche (fashion, cosmetics, gadgets, food, etc.).
- Whether the page is a genuine product or service seller.
- Whether the page looks suspicious or like a scam.

Model selection rule: test candidate models on 50 real Bangladeshi ads (Bangla, English, and Banglish) before choosing one. Online model comparisons for Bengali are mostly written by vendors and must not be relied on alone.

### 7.4 Layer 4 — Human Check (Score 70 and Above)

- Spend about 30 seconds reviewing each lead before outreach.
- Re-check that the ad is still active immediately before contacting.
- Record whether the lead was actually relevant.
- If relevance drops below 85% in a batch, tighten the Layer 1 and Layer 2 rules.

### 7.5 Phone Validation

Bangladeshi mobile numbers must match `01[3-9]\d{8}` (local format) or `+8801[3-9]\d{8}` (international format) and pass libphonenumber validation. Invalid or incomplete numbers are discarded, not guessed.

## 8. Known Limitations

| Limitation | Impact | Mitigation |
|---|---|---|
| Not every page publishes a phone or email | Some leads have no direct contact | Contact through the page's Messenger manually |
| Facebook may show a login wall to logged-out visitors | Page details may be missing | Never scrape while logged in with a personal account; retry later |
| Facebook changes its pages and internal endpoints | Scripts can break without warning | Run a small weekly test; keep the browser fallback ready |
| No paid proxies | Collection speed is limited | Collect only a few hundred pages per day, with delays between requests |
| An empty result does not prove there are no ads | Silent data gaps | Check run errors before treating a collection as complete |
| Tools not yet tested on Bangladeshi ads | Unknown real-world performance | Week 1 test (Section 10) decides whether to proceed |

## 9. Legal, Platform, and Ethical Rules

1. **Platform terms:** Meta's terms restrict automated data collection without permission. Slow, low-volume collection of public data reduces risk but does not remove it.
2. **Data protection:** Bangladesh's Personal Data Protection Ordinance, 2025 was gazetted on 6 November 2025 and amended in 2026. We store only public business contact information, delete data on request, and keep a do-not-contact list. Obtain legal advice before scaling.
3. **Outreach:** Every message is sent individually and personalized, following Section 7 of the [Client Acquisition Playbook](../03-client-acquisition-playbook.md). No automated bulk messaging through Messenger or WhatsApp — this risks bans on our page or number.
4. **Security:** Webhook tokens and database credentials are stored in environment files that are never committed to the repository.

## 10. Implementation Plan

| Week | Activity | Exit Criteria |
|---|---|---|
| 1 | Run MetaAdsCollector locally for one niche (about 200 ads, country BD); test `gemma4:26b` on 30 real ads | Bangladeshi pages are returned, required fields confirmed, AI right on 27 of 30 |
| 2 | Start the PostgreSQL container on the VPS; build the three workflows in the existing n8n; set up NocoDB on the PC | Leads are stored, deduplicated, and scored |
| 3 | Add page details, phone validation, and AI classification; human-check 100 leads | Relevance of qualified leads measured (target 85%+) |
| 4 | Start 20–30 personalized outreach messages per day | Reply rates recorded; scoring weights adjusted |

First test command (local machine):

```bash
pip install meta-ads-collector
meta-ads-collector -q "cosmetics" -c BD -n 20 -o ads.json
```

If `ads.json` contains Bangladeshi pages, continue to Week 2. If it is empty or errors, record the error and switch to the browser fallback.

## 11. Open Questions

These must be answered before the build specification is finalized:

| Question | Why It Matters |
|---|---|
| ~~VPS and local machine RAM, and whether a GPU is available~~ | Answered: VPS 16 cores / 31 GB, no GPU, runs production; PC has a GPU. AI runs on the PC (D-012) |
| First niche to target | Determines search keywords and filters |
| First service to offer (Messenger chatbot, voice agent, order automation) | Changes the definition of a "wrong" lead |

## 12. Sources

- [Meta Graph API — `ads_archive` reference](https://developers.facebook.com/docs/graph-api/reference/ads_archive/)
- [MetaAdsCollector on PyPI](https://pypi.org/project/meta-ads-collector/)
- [check-if-email-exists (Reacher)](https://github.com/reacherhq/check-if-email-exists)
- [Bangladesh PDPO 2025 compliance overview](https://bd-scl.com/insights/personal-data-protection-ordinance-2025-compliance.html)
- [Firecrawl alternatives — self-hosted limitations](https://hackceleration.com/labs/alternatives/firecrawl-alternatives)

## 13. Related Documents

- [Installation Guide](lead-generation-installation-guide.md) — step-by-step setup of every tool
- [Integration Guide](lead-generation-integration-guide.md) — connecting the tools and daily operation
- [Client Acquisition & Lead Generation Playbook](../03-client-acquisition-playbook.md)
- [Business Decisions Log](../decisions/business-decisions.md) — see D-011 and D-012
- [Operations Documentation Index](README.md)

---

## Operating Principle

Fewer, verified leads are better than many unverified ones. Measure lead quality on every batch, and change the filters when the evidence says so.
