#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p logs

echo "Starting backend..."
bash scripts/start_backend.sh > logs/backend.log 2>&1 &
BACKEND_PID=$!
echo "Backend PID: $BACKEND_PID"
printf '%s\n' "$BACKEND_PID" > logs/pids

echo "Waiting for backend to be ready..."
for i in $(seq 1 20); do
  if curl -sf http://localhost:8000/api/projects > /dev/null 2>&1; then
    echo "Backend ready."
    break
  fi
  sleep 1
done

echo "Starting frontend..."
bash scripts/start_frontend.sh > logs/frontend.log 2>&1 &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"
printf '%s\n' "$FRONTEND_PID" >> logs/pids

echo ""
echo "Context Visualizer running:"
echo "  Frontend → http://localhost:5173"
echo "  Backend  → http://localhost:8000"
echo "  Logs     → logs/backend.log, logs/frontend.log"
echo ""
echo "Press Ctrl+C to stop both."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Stopped.'" SIGINT SIGTERM
wait $BACKEND_PID $FRONTEND_PID
