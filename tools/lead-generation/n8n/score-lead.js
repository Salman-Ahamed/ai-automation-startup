// n8n Code node: "Filter and Score"
// Mode: Run Once for Each Item. Language: JavaScript.
// Input: the Webhook node output (the lead is in $json.body).
// Output: one item with the lead, the Layer 1 result and the Layer 2 score.
//
// Thresholds are starting values. Change them after the first human-checked batch.

const lead = $json.body ?? $json;

// ---------- Layer 1: hard filters ----------
const EXCLUDED_CATEGORY_WORDS = [
  'politic', 'government', 'ngo', 'non-profit', 'nonprofit', 'charity',
  'agency', 'marketing', 'advertising', 'freelancer', 'news', 'media',
  'রাজনৈতিক', 'সরকারি',
];
const MAX_FOLLOWERS = 500000;   // larger pages are usually brands with their own teams

const category = String(lead.category || '').toLowerCase();
let hardReason = null;

if (!lead.page_id) hardReason = 'missing page_id';
else if ((lead.active_ads || 0) < 1) hardReason = 'no active ads';
else if (!lead.message_cta) hardReason = 'no message or WhatsApp signal';
else if (EXCLUDED_CATEGORY_WORDS.some(w => category.includes(w))) hardReason = `excluded category: ${lead.category}`;
else if ((lead.followers || 0) > MAX_FOLLOWERS) hardReason = 'too large (likely a brand)';

// ---------- Layer 2: rule-based score (out of 100) ----------
let score = 0;
const ads = lead.active_ads || 0;
const days = lead.max_running_days || 0;
const followers = lead.followers || 0;

if (ads >= 3) score += 25; else if (ads === 2) score += 15; else if (ads === 1) score += 5;
if (days >= 30) score += 20; else if (days >= 14) score += 10;
if (lead.message_cta) score += 20;
if (lead.phone) score += 15;
if (!lead.website) score += 10;
if (followers >= 1000 && followers <= 200000) score += 10;

const finalScore = hardReason === null ? score : 0;
let status = 'Researching';                 // waits for the AI check
if (hardReason !== null) status = 'Disqualified';
else if (finalScore < 60) status = 'Low Priority';

// Lead priority, as in the Client Acquisition Playbook (section 5.3)
let priority = 'Low';
if (hardReason !== null) priority = 'Disqualified';
else if (finalScore >= 80) priority = 'High';
else if (finalScore >= 60) priority = 'Medium';

// Output ONLY columns that exist in the "leads" table, so the Postgres
// "Insert or Update" node can map them automatically.
return {
  json: {
    page_id: String(lead.page_id || ''),
    page_name: lead.page_name ?? null,
    page_url: lead.page_url ?? null,
    category: lead.category ?? null,
    followers: lead.followers ?? null,
    phone: lead.phone ?? null,
    email: lead.email ?? null,
    website: lead.website ?? null,
    intro: lead.intro ?? null,
    active_ads: ads,
    max_running_days: days,
    message_cta: Boolean(lead.message_cta),
    sample_ad_text: lead.sample_ad_text ?? null,
    keyword: lead.keyword ?? null,
    hard_filter_passed: hardReason === null,
    hard_filter_reason: hardReason,
    rule_score: finalScore,
    lead_priority: priority,
    auto_status: status,
  },
};
