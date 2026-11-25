#!/bin/bash
# Post to a Discord channel. Usage: tools/discord/push.sh <alerts|analysis|signals> "message"   (or text on stdin)
# DISCORD_GOLD_SIGNALS_WEBHOOK = the signals channel (one-way trade ideas, only when a setup is confirmed).
# Webhook URLs live in .env (git-ignored): DISCORD_GOLD_WEBHOOK (alerts), DISCORD_GOLD_ANALYSIS_WEBHOOK (analysis).
# Never print or commit them. Discord's limit is 2000 characters per message; this cuts at 1900.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
set -a; . "$ROOT/.env"; set +a
# Kill switch: DISCORD_PUSH=off in .env stops every post (turned OFF on 25 Nov 2026 at the trader's request).
if [ "${DISCORD_PUSH:-on}" = "off" ]; then echo "Discord pushes are OFF (DISCORD_PUSH=off in .env); nothing sent"; exit 0; fi
case "${1:-}" in
  alerts) URL="${DISCORD_GOLD_WEBHOOK:-}";;
  analysis) URL="${DISCORD_GOLD_ANALYSIS_WEBHOOK:-}";;
  signals) URL="${DISCORD_GOLD_SIGNALS_WEBHOOK:-}";;
  *) echo "first argument must be alerts, analysis or signals"; exit 2;;
esac
[ -n "$URL" ] || { echo "webhook for $1 missing in .env"; exit 2; }
shift
MSG="${1:-$(cat)}"
JSON=$(python3 -c 'import json,sys; print(json.dumps({"content": sys.argv[1][:1900], "allowed_mentions": {"parse": []}}))' "$MSG")
CODE=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d "$JSON" "$URL")
if [ "$CODE" = "204" ] || [ "$CODE" = "200" ]; then echo "sent ($CODE)"; else echo "failed ($CODE)"; exit 1; fi
