// n8n Code node: "Validate AI Result"
// Mode: Run Once for Each Item. Language: JavaScript.
// Input: the Webhook "lead-ai-result" (classify.py on the PC posts here).
// Keeps only the fields the AI step may write, and checks their values,
// so a wrong or malicious request cannot change any other field.

const body = $json.body ?? $json;
const ALLOWED_STATUS = ['Qualified', 'Disqualified', 'Researching'];

const pageId = String(body.page_id || '').trim();
if (!pageId) throw new Error('page_id is missing');
if (!ALLOWED_STATUS.includes(body.auto_status)) {
  throw new Error(`auto_status not allowed: ${body.auto_status}`);
}

const bool = v => (typeof v === 'boolean' ? v : null);
const text = (v, max) => (v == null ? null : String(v).slice(0, max));
const now = new Date().toISOString();

return {
  json: {
    page_id: pageId,
    ai_niche: text(body.ai_niche, 60),
    ai_is_seller: bool(body.ai_is_seller),
    ai_suspicious: bool(body.ai_suspicious),
    ai_reason: text(body.ai_reason, 300),
    ai_model: text(body.ai_model, 80),
    auto_status: body.auto_status,
    ai_checked_at: now,
    updated_at: now,
  },
};
