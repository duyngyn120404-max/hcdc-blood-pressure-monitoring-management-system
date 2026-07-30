#!/usr/bin/env bash
# Run the RAG document ingestion pipeline: parse -> chunk -> embed -> index (Qdrant + ES)
#
# Usage:
#   ./scripts/ingest_rag.sh
#   ./scripts/ingest_rag.sh --chunk-size 512 --chunk-overlap 64
#   ./scripts/ingest_rag.sh --collection-name my_collection --es-index-name my_index
#
# All flags are optional — defaults are read from .env / configs/ai_config.yaml.
# Raw data must be placed at:
#   data/raw_files/passage.csv
#   data/temp_files/flatten_tables/   (directory of JSON files)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_ROOT"

# Load .env if present
if [[ -f ".env" ]]; then
    set -o allexport
    source .env
    set +o allexport
fi

echo "=== RAG Ingestion Pipeline ==="
echo "Project root : $PROJECT_ROOT"
echo "Started at   : $(date -Iseconds)"
echo ""

python -m services.chat.rag.data_ingestion.pipeline "$@"

echo ""
echo "Finished at  : $(date -Iseconds)"
