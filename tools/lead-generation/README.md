# Lead Generation Tools

Reference implementation of the free, self-hosted Facebook business lead pipeline.
The AI model and the collector run on the PC; the VPS keeps only the lead database
(one small PostgreSQL container) and uses the n8n that already runs there.

| Folder | Runs On | Contents |
|---|---|---|
| `collector/` | PC | `collect.py` (Ad Library, page details, phone check), `classify.py` (local Ollama AI), `.env.example`, daily run scripts |
| `vps/` | VPS | `docker-compose.yml` (one capped PostgreSQL 16 container), `.env.example`, `init/` (schema, trigger, app user) |
| `n8n/` | Pasted into the existing n8n | Code nodes: `score-lead.js` (Filter and Score), `validate-ai-result.js` (Validate AI Result) |

NocoDB (lead review screen) runs on the PC in Docker Desktop and reaches the database through an SSH tunnel.

Never commit `.env` files, `state.sqlite3`, or the `collector/out/` folder.
