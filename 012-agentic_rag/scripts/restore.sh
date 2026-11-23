#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE="${1:-}"

if [[ -z "$SOURCE" || ! -d "$SOURCE" ]]; then
  echo "Usage: $0 /path/to/backup_dir"
  exit 1
fi

mkdir -p "$ROOT_DIR/data"

if [[ -f "$SOURCE/agentic_rag.db" ]]; then
  cp "$SOURCE/agentic_rag.db" "$ROOT_DIR/data/agentic_rag.db"
  echo "Restored SQLite database"
fi

if [[ -d "$SOURCE/documents" ]]; then
  mkdir -p "$ROOT_DIR/documents"
  cp -R "$SOURCE/documents/." "$ROOT_DIR/documents/"
  echo "Restored documents"
fi

echo "Restore complete. Restart the API and re-index products if needed:"
echo "  PYTHONPATH=. python scripts/index_products.py"
