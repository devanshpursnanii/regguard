#!/usr/bin/env python3
"""
Run the full preprocessing pipeline:
1. Chunk the Google privacy policy (adds metadata).
2. Build Flat‑RAG index.
3. Build RAPTOR index.
4. Verify the created chunks.
"""

import subprocess
import sys
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def run(cmd: str, description: str):
    print(f"\n=== {description} ===")
    result = subprocess.run(cmd, shell=True, cwd=PROJECT_ROOT)
    if result.returncode != 0:
        sys.exit(f"❌ Command failed ({description}): {cmd}")

if __name__ == "__main__":
    run("python3 chunk_policy.py", "Chunking policy documents")
    run("python3 flatrag/build_flat_index.py", "Building Flat‑RAG index")
    run("python3 raptor/build_raptor_index.py", "Building RAPTOR index")
    run("python3 scripts/verify_chunks.py", "Verifying chunk metadata")
    print("\n🎉 All steps completed successfully.")