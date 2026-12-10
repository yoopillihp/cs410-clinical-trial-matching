#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "$0")" && pwd)"
input_dir="${1:-$root_dir/data/corpus}"
index_dir="${2:-$root_dir/indexes/demo}"
thread_count="${THREADS:-2}"

python -m pyserini.index.lucene \
  -collection JsonCollection \
  -input "$input_dir" \
  -index "$index_dir" \
  -generator DefaultLuceneDocumentGenerator \
  -threads "$thread_count" \
  -fields title eligibility \
  -storeRaw
