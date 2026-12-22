#!/usr/bin/env bash
# reindex_all.sh – delete existing vector DBs and rebuild indexes for all pipelines
set -e
PROJECT_ROOT=$(cd "$(dirname "$0")/.." && pwd)

echo "\n🗑️ Removing existing vector stores..."
rm -rf "$PROJECT_ROOT/data/vector_db/flat_rag"
rm -rf "$PROJECT_ROOT/data/vector_db/raptor"
rm -rf "$PROJECT_ROOT/data/vector_db/graphrag"

echo "✅ Old vector stores removed."

# Re-run chunking to ensure fresh metadata
echo "\n🔧 Running chunk_policy.py to generate enriched policy_chunks.json"
python "$PROJECT_ROOT/chunk_policy.py"

# Build Flat‑RAG index
echo "\n🚀 Building Flat‑RAG index"
python "$PROJECT_ROOT/flatrag/build_flat_index.py"

# Build RAPTOR index
echo "\n🚀 Building RAPTOR index"
python "$PROJECT_ROOT/raptor/build_raptor_index.py"

# (GraphRAG index is built via separate script if needed)

echo "\n✅ Re‑indexing complete. You can now verify with scripts/verify_chunks.py"
