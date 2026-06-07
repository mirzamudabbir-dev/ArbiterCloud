#!/usr/bin/env bash
set -e

cd "$(dirname "$0")/.."

echo "[dev] starting backend + optimizer worker..."

# Backend API
uv run uvicorn app.main:app --reload --port 8000 &
BACKEND_PID=$!

# RQ optimizer worker
uv run rq worker optimizer &
WORKER_PID=$!

echo "[dev] backend PID=$BACKEND_PID  worker PID=$WORKER_PID"
echo "[dev] ctrl+c to stop both"

trap "kill $BACKEND_PID $WORKER_PID 2>/dev/null; exit" INT TERM

wait
