#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${1:-$ROOT_DIR/data/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$BACKUP_DIR/$STAMP"

mkdir -p "$TARGET"

if [[ -f "$ROOT_DIR/data/agentic_rag.db" ]]; then
  cp "$ROOT_DIR/data/agentic_rag.db" "$TARGET/agentic_rag.db"
fi

if [[ -d "$ROOT_DIR/documents" ]]; then
  cp -R "$ROOT_DIR/documents" "$TARGET/documents"
fi

# Optional Qdrant snapshot via HTTP API when available.
if curl -fsS "http://localhost:6333/collections" >/dev/null 2>&1; then
  curl -fsS -X POST \
    "http://localhost:6333/collections/medusa_products/snapshots" \
    -o "$TARGET/qdrant_snapshot_create.json" || true
fi

echo "Backup written to $TARGET"
