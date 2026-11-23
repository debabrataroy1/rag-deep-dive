# Medusa Agentic RAG

Production-oriented Agentic RAG assistant for a Medusa v2 storefront.

## Stack

- FastAPI application API
- LangGraph agent orchestration
- Ollama (`llama3.2` chat for now, Nomic embeddings)
- Qdrant vector search
- SQLite conversation/audit persistence
- Existing Medusa v2 commerce APIs

## Quick start (local)

```bash
cp .env.example .env
# edit Medusa key and service URLs

PYTHONPATH=. python scripts/index_products.py
# Use 8100 when the Medusa Next.js storefront already occupies 8000
PYTHONPATH=. uvicorn main:app --reload --host 0.0.0.0 --port 8100
```

Health: `GET /health`  
Docs: `http://localhost:8100/docs`

### Storefront chat widget

The Medusa storefront proxies chat through `POST /api/chat` to this API:

- Storefront env: `CHAT_API_URL=http://localhost:8100`, `CHAT_API_KEY=dev-cust-a`
- Keep Medusa on `:9000`, storefront on `:8000`, this agent on `:8100`

### Useful endpoints

- `GET /api/v1/products`
- `GET /api/v1/search?q=sweatpants`
- `POST /api/v1/rag/answer`
- `POST /api/v1/chat` (requires `X-API-Key` for customer/support/admin flows)
- `POST /api/v1/conversations`

### Dev API keys

Configured in `.env` via `API_KEYS`:

- `dev-cust-a` → customer `cust_A`
- `dev-cust-b` → customer `cust_B`
- `dev-support` → support
- `dev-admin` → admin

Example:

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-cust-a' \
  -d '{"query":"Find Medusa sweatpants"}'
```

## Evaluation

```bash
PYTHONPATH=. python scripts/run_evaluation.py
```

Report: `data/evaluation_report.json`

## Tests

```bash
PYTHONPATH=. python -m pytest tests/unit -q
PYTHONPATH=. python -m pytest tests/integration -q
```

## Docker

Requires Docker. Medusa and Ollama are expected on the host.

```bash
docker compose up --build
```

Then index products:

```bash
docker compose exec api python scripts/index_products.py
```

## Backup and recovery

Backup SQLite + documents (+ best-effort Qdrant snapshot request):

```bash
chmod +x scripts/backup.sh scripts/restore.sh
./scripts/backup.sh
```

Restore:

```bash
./scripts/restore.sh data/backups/<timestamp>
PYTHONPATH=. python scripts/index_products.py
```

## Phase status

1. Medusa integration — done  
2. RAG infrastructure — done  
3. Ingestion/sync — done  
4. Production RAG pipeline — done  
5. LangGraph agent — done  
6. Conversation context — done  
7. Security controls — done  
8. Evaluation + Docker — done  
