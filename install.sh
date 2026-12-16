#!/usr/bin/env bash
# Link the BWM skill into every agent skills directory found (or the ones given).
# Usage: ./install.sh              # ~/.agents/skills plus any of ~/.claude, ~/.codex, ~/.cursor, ~/.gemini that exist
#        ./install.sh DIR [DIR...] # explicit skills directories
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
targets=("$@")
if [ ${#targets[@]} -eq 0 ]; then
  targets=("$HOME/.agents/skills")
  for d in .claude .codex .cursor .gemini; do
    [ -d "$HOME/$d" ] && targets+=("$HOME/$d/skills")
  done
fi
for t in "${targets[@]}"; do
  mkdir -p "$t"
  ln -sfn "$here/plugin/skills/bwm" "$t/bwm"
  echo "linked $t/bwm -> $here/plugin/skills/bwm"
done
