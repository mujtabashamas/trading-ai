#!/usr/bin/env bash
# Install the Trading Desk Crew: Risk & Journal: copy the agents and the /desk command into .claude/ and create your profile.
# Usage: ./install.sh      (run from the folder you will start Claude Code in)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CREW="$HERE/trading-crew"
command -v python3 >/dev/null || { echo "Python 3 is required" >&2; exit 1; }

mkdir -p "$HERE/.claude/agents" "$HERE/.claude/commands"
cp "$CREW"/agents/*.md "$HERE/.claude/agents/"
cp "$CREW"/commands/*.md "$HERE/.claude/commands/"
echo "Installed the agents and the /desk command into $HERE/.claude/"

if [ ! -f "$CREW/profile/trader-profile.md" ]; then
  cp "$CREW/profile/trader-profile.template.md" "$CREW/profile/trader-profile.md"
  echo "Created $CREW/profile/trader-profile.md from the template. Fill it in before you use the agents."
fi

(cd "$CREW" && python3 -I -m unittest discover -s tests >/dev/null 2>&1) && echo "OK: the scripts' own tests pass on this machine" || echo "The self-tests failed on this machine. Check your Python 3 install."
echo
echo "Start (or restart) Claude Code in $HERE, then try: Marshal, where does my day stand?"
