#!/usr/bin/env bash
# Stop only the processes up.sh started (by recorded PID / process group). Evidence is kept.
VERIFY_DIR="${VERIFY_DIR:-/tmp/antares-verify}"
[ -f "$VERIFY_DIR/pids" ] || { echo "nothing recorded in $VERIFY_DIR/pids"; exit 0; }
while IFS='=' read -r name pid; do
  [ -n "$pid" ] || continue
  # setsid made each launcher its own process-group leader: kill the whole group.
  case "$name" in
    listener*|parent*) [ "$pid" -gt 1 ] && kill "$pid" 2>/dev/null ;;
    *) kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true ;;
  esac
done < "$VERIFY_DIR/pids"
sleep 3
while IFS='=' read -r name pid; do
  case "$name" in
    listener*|parent*) [ "$pid" -gt 1 ] && kill -KILL "$pid" 2>/dev/null ;;
    *) [ -n "$pid" ] && kill -0 -- "-$pid" 2>/dev/null && kill -KILL -- "-$pid" 2>/dev/null ;;
  esac
done < "$VERIFY_DIR/pids"
sleep 1
rm -f "$VERIFY_DIR/pids" "$VERIFY_DIR/front.launcher.pid"
for p in 8080 3000; do
  ss -ltn "sport = :$p" | grep -q LISTEN && echo "WARNING: port $p still listening (not ours to kill by name; inspect with: ss -ltnp 'sport = :$p')"
done
echo "stopped; evidence kept in $VERIFY_DIR/evidence"
