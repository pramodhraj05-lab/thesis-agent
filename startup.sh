#!/bin/sh
[ -d rag/chroma_db ] || python rag/build_index.py
exec uvicorn server:app --host 0.0.0.0 --port 8000
