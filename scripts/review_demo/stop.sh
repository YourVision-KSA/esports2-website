#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
for f in "$HERE"/*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done
echo stopped
