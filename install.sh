#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HOME/.claude/skills"
ln -sfn "$here/skill" "$HOME/.claude/skills/bwm"
echo "linked $HOME/.claude/skills/bwm -> $here/skill"
