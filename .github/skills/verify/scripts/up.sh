#!/usr/bin/env bash
# Start an isolated AntaREST stack (backend :8080 + Vite dev server :3000) from an empty data dir.
# Usage: scripts/up.sh            (idempotent: refuses if the ports are taken by something else)
# State lives in $VERIFY_DIR (default /tmp/antares-verify); evidence goes to $VERIFY_DIR/evidence.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
VERIFY_DIR="${VERIFY_DIR:-/tmp/antares-verify}"
BACK_PORT=8080   # hardcoded in antarest/main.py and in webapp/vite.config.ts proxy
FRONT_PORT=3000  # strictPort in webapp/vite.config.ts

for p in $BACK_PORT $FRONT_PORT; do
  if ss -ltn "sport = :$p" | grep -q LISTEN && [ ! -f "$VERIFY_DIR/pids" ]; then
    echo "port $p is already used by something we did not start; refusing to double-drive" >&2
    exit 1
  fi
done
if [ -f "$VERIFY_DIR/pids" ]; then echo "already up (see $VERIFY_DIR/pids); run scripts/down.sh first for a clean start"; exit 0; fi

# Keep evidence from earlier runs; wipe everything else.
mkdir -p "$VERIFY_DIR"
find "$VERIFY_DIR" -mindepth 1 -maxdepth 1 ! -name evidence -exec rm -rf {} +
mkdir -p "$VERIFY_DIR"/{studies,internal,tmp,matrices,archives,evidence}

# Seed: one real study, scanned by the watcher.
cp -r "$REPO/examples/studies/STA-mini" "$VERIFY_DIR/studies/STA-mini"

cat > "$VERIFY_DIR/application.yaml" <<EOF
security:
  disabled: true
db:
  url: "sqlite:///$VERIFY_DIR/database.db"
storage:
  tmp_dir: $VERIFY_DIR/tmp
  matrixstore: $VERIFY_DIR/matrices
  matrixstore_format: "feather"
  archive_dir: $VERIFY_DIR/archives
  workspaces:
    default:
      path: $VERIFY_DIR/internal/
    studies:
      path: $VERIFY_DIR/studies/
launcher:
  default: local
  launchers:
    - id: local
      name: my_local
      type: local
      binaries:
        700: path/to/700
      enable_nb_cores_detection: true
server:
  worker_threadpool_size: 12
  services:
    - watcher
logging:
  level: INFO
  logfile: $VERIFY_DIR/antarest.log
debug: False
EOF

cd "$REPO"
setsid uv run python antarest/main.py -c "$VERIFY_DIR/application.yaml" --auto-upgrade-db --no-front \
  > "$VERIFY_DIR/backend.out" 2>&1 &
BACK_PID=$!
(cd webapp && setsid npm run dev > "$VERIFY_DIR/front.out" 2>&1 &
 echo $! > "$VERIFY_DIR/front.launcher.pid")
echo "back=$BACK_PID" > "$VERIFY_DIR/pids"
echo "front=$(cat "$VERIFY_DIR/front.launcher.pid")" >> "$VERIFY_DIR/pids"

# Ready = API healthy AND Vite serving AND the seeded study is indexed (migrations + scan done).
for i in $(seq 1 90); do
  if curl -fs localhost:$BACK_PORT/health >/dev/null 2>&1 && curl -fs localhost:$FRONT_PORT/ >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fs localhost:$BACK_PORT/health >/dev/null || { echo "backend not healthy; see $VERIFY_DIR/backend.out" >&2; exit 1; }
curl -fs localhost:$FRONT_PORT/ >/dev/null || { echo "vite not up; see $VERIFY_DIR/front.out" >&2; exit 1; }

# Record the real listeners (and their parents, e.g. npm) so down.sh can stop exactly what we started.
for p in $BACK_PORT $FRONT_PORT; do
  lp=$(ss -ltnp "sport = :$p" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
  if [ -n "$lp" ]; then echo "listener$p=$lp" >> "$VERIFY_DIR/pids"; echo "parent$p=$(ps -o ppid= -p "$lp" | tr -d ' ')" >> "$VERIFY_DIR/pids"; fi
done

curl -fs -X POST "localhost:$BACK_PORT/v1/watcher/_scan?path=studies" >/dev/null || true
for i in $(seq 1 30); do
  if curl -fs localhost:$BACK_PORT/v1/studies | grep -q STA-mini; then echo "ready: UI http://localhost:$FRONT_PORT  API http://localhost:$BACK_PORT"; exit 0; fi
  sleep 2
done
echo "STA-mini never appeared in /v1/studies; see $VERIFY_DIR/backend.out" >&2
exit 1
