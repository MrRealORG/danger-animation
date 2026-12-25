#!/usr/bin/env bash
set -euo pipefail
# Push Danger Animation v6.0 to your GitHub repository (requires your GitHub auth/PAT)
REMOTE="${1:-https://github.com/MrRealORG/danger-animation.git}"
BRANCH="${2:-v6.0}"
git remote set-url origin "$REMOTE" || git remote add origin "$REMOTE"
git push -u origin "$BRANCH"
echo "Pushed Danger Animation v6.0 to $REMOTE ($BRANCH)"
