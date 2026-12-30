#!/bin/bash
# Run by the owner in the machine's own window: signs in Codex, then Antigravity. No password is typed here.
asrun() { sudo runuser -u runner -- env -i HOME=/home/runner USER=runner TERM="${TERM:-xterm}" LANG=C.UTF-8 PATH=/home/runner/.local/bin:/usr/local/bin:/usr/bin:/bin "$@"; }
echo; echo "STEP 1 of 2: ChatGPT (Codex)"
asrun codex login status >/dev/null 2>&1 && echo "Already signed in." || asrun codex login --device-auth
echo; echo "STEP 2 of 2: Antigravity"
asrun agy login --status >/dev/null 2>&1 && echo "Already signed in." || asrun agy login --no-browser
echo; echo "RESULT"
asrun codex login status; asrun agy login --status
echo "Done. You can close this window."
