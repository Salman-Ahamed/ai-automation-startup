// n8n Code node: "Build AI Request"
// Mode: Run Once for Each Item. Language: JavaScript.
// Builds the Ollama /api/chat request body as an object, so ad text with
// quotes or new lines can never break the JSON.
// It reads the lead from the "Filter and Score" node (not from the Postgres
// node before it), so it works whatever the Postgres node returns.

const lead = $('Filter and Score').item.json;

const MODEL = 'qwen3:8b';   // change to the model you pulled, e.g. 'qwen3:4b' on a small VPS

const system = [
  'You classify Bangladeshi Facebook business pages from their ad text.',
  'The text may be Bangla, English or Banglish. Answer only with the JSON requested.',
  'niche: one or two English words such as fashion, cosmetics, gadgets, food, home decor, education, services, other.',
  'is_seller: true only if the page sells its own products or services to customers.',
  'suspicious: true if the ad looks like a scam, gambling, adult content, fake investment,',
  'or a reseller of ad accounts or followers.',
  'reason: one short English sentence.',
].join(' ');

const user = [
  `Page name: ${lead.page_name || ''}`,
  `Category: ${lead.category || ''}`,
  'Ad text:',
  (lead.sample_ad_text || '').slice(0, 2000),
].join('\n');

return {
  json: {
    page_id: lead.page_id,
    ollama_body: {
      model: MODEL,
      stream: false,
      think: false,
      options: { temperature: 0 },
      format: {
        type: 'object',
        properties: {
          niche: { type: 'string' },
          is_seller: { type: 'boolean' },
          suspicious: { type: 'boolean' },
          reason: { type: 'string' },
        },
        required: ['niche', 'is_seller', 'suspicious', 'reason'],
      },
      messages: [
        { role: 'system', content: system },
        { role: 'user', content: user },
      ],
    },
  },
};
