#!/bin/bash
# Start DGM Review (if it is not running) and open it in the browser.
cd "$(dirname "$0")"
mkdir -p data
[ -f config.json ] || cp config.example.json config.json
PORT=$(node -e "console.log(require('./config.json').port||7790)" 2>/dev/null || echo 7790)
if ! curl -s -m 1 "http://127.0.0.1:$PORT/api/library" -o /dev/null; then
  nohup node server.mjs > data/server.log 2>&1 &
  for i in $(seq 1 30); do curl -s -m 1 "http://127.0.0.1:$PORT/" -o /dev/null && break; sleep 0.3; done
fi
URL="http://127.0.0.1:$PORT/${1:-}"
if command -v open >/dev/null 2>&1; then open "$URL"; elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"; else echo "Open $URL in your browser"; fi
