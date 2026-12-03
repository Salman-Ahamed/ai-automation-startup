# Lead Generation Tools

Reference implementation of the free, self-hosted Facebook business lead pipeline.

| Folder | Runs On | Contents |
|---|---|---|
| `vps/` | VPS | `docker-compose.yml` (PostgreSQL, n8n, Ollama, NocoDB), `.env.example`, database schema |
| `collector/` | Local computer | `collect.py`, `requirements.txt`, `keywords.txt`, `.env.example`, daily run scripts |
| `n8n/` | Pasted into n8n | Code node scripts for filtering, scoring, and AI classification |

Start here:

1. [Installation Guide](../../docs/operations/lead-generation-installation-guide.md)
2. [Integration Guide](../../docs/operations/lead-generation-integration-guide.md)
3. [System Specification](../../docs/operations/facebook-lead-generation-system.md)

Never commit `.env` files, `state.sqlite3`, or the `collector/out/` folder.
