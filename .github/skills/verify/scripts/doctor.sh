#!/usr/bin/env bash
# Read-only: is the stack up.sh started worth driving?
VERIFY_DIR="${VERIFY_DIR:-/tmp/antares-verify}"
ok=0
chk() { if eval "$2" >/dev/null 2>&1; then echo "OK   $1"; else echo "FAIL $1"; ok=1; fi; }
chk "pids recorded by up.sh"            "[ -f $VERIFY_DIR/pids ]"
chk "recorded processes alive"          "(while IFS== read -r n p; do kill -0 \"\$p\" || exit 1; done < \"$VERIFY_DIR/pids\")"
chk "backend /health on :8080"          "curl -fs localhost:8080/health"
chk "backend serves our scratch DB"     "[ -f $VERIFY_DIR/database.db ] && curl -fs localhost:8080/v1/studies | grep -q STA-mini"
chk "vite on :3000 proxies the API"     "curl -fs localhost:3000/health"
chk "chrome available"                  "[ -x \${CHROME:-/usr/bin/google-chrome} ]"
echo "version: $(curl -fs localhost:8080/version 2>/dev/null)"
exit $ok
