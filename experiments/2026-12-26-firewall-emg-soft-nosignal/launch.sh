#!/bin/bash
# F7.2.10 launcher (Git Bash). Claims the CPU (shared-claims rule, AGENTS.md), retrying every 15 min until
# 2026-12-30 00:00 UTC. Starts run.py only on exit 0. run.py writes the Windows pid of its Python process to
# run.pid; the launcher attaches that pid to the claim. If the attach fails, it kills the job tree and releases
# the claim. A refusal (exit 3) never starts the job.
# Usage from the repo root:  bash experiments/2026-12-26-firewall-emg-soft-nosignal/launch.sh [ram_gb]
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO" || exit 1
PY=.venv/Scripts/python.exe
OUT="${FIDETYPE_BCI_DATA:-D:/bci-data}/derived/2026-12-26-firewall-emg-soft-nosignal"
RAM="${1:-2}"     # see README: at least 2 GB (F6.2.12 advice), or measured peak + 0.5 GB if higher
DEADLINE=$(date -u -d "2026-12-30T00:00:00Z" +%s)
mkdir -p "$OUT"
while true; do
  res=$($PY -I tools/session/claims.py cpu --owner claude --threads 1 --hours 4 --ram-gb "$RAM" --note "F7.2.10 run" 2>&1)
  rc=$?
  echo "$(date -u +%FT%TZ) claim rc $rc: $res"
  if [ $rc -eq 0 ]; then
    id=$(echo "$res" | grep -oE '\b[0-9a-f]{8}\b' | head -1)
    if [ -z "$id" ]; then echo "claim granted but no id parsed; not started: $res"; exit 6; fi
    rm -f "$OUT/run.pid"
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
      nohup $PY -I experiments/2026-12-26-firewall-emg-soft-nosignal/run.py > "$OUT/stdout.log" 2>&1 &
    bpid=$!
    bwpid=$(cat /proc/$bpid/winpid 2>/dev/null || echo "")
    for _ in $(seq 1 120); do [ -s "$OUT/run.pid" ] && break; sleep 1; done
    if [ ! -s "$OUT/run.pid" ]; then
      echo "run.pid not written; killing the started process tree, then releasing claim $id"
      if [ -n "$bwpid" ]; then taskkill //T //F //PID "$bwpid"; else kill "$bpid" 2>/dev/null; fi
      $PY -I tools/session/claims.py release "$id" --owner claude
      exit 4
    fi
    wpid=$(cat "$OUT/run.pid")
    if ! $PY -I tools/session/claims.py attach "$id" --owner claude --pid "$wpid"; then
      echo "attach failed; stopping the job tree (a job never runs without an attached claim), releasing claim $id"
      taskkill //T //F //PID "$wpid"
      if [ -n "$bwpid" ]; then taskkill //T //F //PID "$bwpid" 2>/dev/null; fi
      $PY -I tools/session/claims.py release "$id" --owner claude
      exit 5
    fi
    echo "LAUNCHED claim $id windows pid $wpid"
    exit 0
  fi
  if [ $rc -ne 3 ]; then echo "claim error rc $rc; not started"; exit 2; fi
  if [ "$(date -u +%s)" -ge "$DEADLINE" ]; then echo "deadline 2026-12-30 reached; not started"; exit 3; fi
  sleep 900
done
