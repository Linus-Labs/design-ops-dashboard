#!/bin/zsh
cd "$(dirname "$0")"
if ! curl -s -o /dev/null http://127.0.0.1:8797/none; then (sleep 1; open http://127.0.0.1:8797) & exec python3 server.py; fi
open http://127.0.0.1:8797
