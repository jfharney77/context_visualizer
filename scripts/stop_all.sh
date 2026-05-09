#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$SCRIPT_DIR/.."
PIDS_FILE="$ROOT/logs/pids"

stopped=0

kill_pid() {
  local pid="$1" label="$2"
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null && echo "Stopped $label (PID $pid)."
    stopped=$((stopped + 1))
  fi
}

kill_port() {
  local port="$1" label="$2"
  local pid
  pid=$(lsof -ti tcp:"$port" 2>/dev/null || true)
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null && echo "Stopped $label (port $port, PID $pid)."
    stopped=$((stopped + 1))
  fi
}

if [ -f "$PIDS_FILE" ]; then
  mapfile -t pids < "$PIDS_FILE"
  [ -n "${pids[0]:-}" ] && kill_pid "${pids[0]}" "backend"
  [ -n "${pids[1]:-}" ] && kill_pid "${pids[1]}" "frontend"
  rm -f "$PIDS_FILE"
else
  kill_port 8000 "backend"
  kill_port 5173 "frontend"
fi

if [ "$stopped" -eq 0 ]; then
  echo "No running processes found."
fi
