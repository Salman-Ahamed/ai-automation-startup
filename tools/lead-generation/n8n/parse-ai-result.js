// n8n Code node: "Parse AI Result"
// Mode: Run Once for Each Item. Language: JavaScript.
// Input: the HTTP Request node that called Ollama /api/chat.
// The page_id comes from the "Build AI Request" node of the same item.

const pageId = $('Build AI Request').item.json.page_id;

let result = {};
try {
  result = JSON.parse($json.message.content);
} catch (error) {
  // Leave result empty: the lead stays 'Researching' for a human to check.
}

const isSeller = typeof result.is_seller === 'boolean' ? result.is_seller : null;
const suspicious = typeof result.suspicious === 'boolean' ? result.suspicious : null;

let status = 'Researching';                       // AI answer missing or unclear
if (suspicious === true || isSeller === false) status = 'Disqualified';
else if (suspicious === false && isSeller === true) status = 'Qualified';

return {
  json: {
    page_id: pageId,
    ai_niche: result.niche ?? null,
    ai_is_seller: isSeller,
    ai_suspicious: suspicious,
    ai_reason: result.reason ?? 'AI response could not be read',
    auto_status: status,
  },
};
