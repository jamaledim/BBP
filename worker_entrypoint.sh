#!/bin/bash

set -e

export PYTHONPATH=".:$(realpath /app)"
echo "PYTHONPATH set to: $PYTHONPATH"

cd /app/django_app

echo "Starting Celery Workers and Beat in one container..."

# Main worker: scan jobs
celery -A worker worker --loglevel=info --concurrency=2 -Q celery --hostname=scan_worker@%h --max-memory-per-child=1024000 &
scan_worker_pid=$!

# BugHound worker: fetch jobs (separate pool so fetches don't block scans)
celery -A worker worker --loglevel=info --concurrency=1 -Q bughound --hostname=bh_worker@%h --max-memory-per-child=1024000 &
bh_worker_pid=$!

# Watch Fresh worker: freshness scans, concurrency=1 to avoid stampeding
celery -A worker worker --loglevel=info --concurrency=1 -Q watch_fresh --hostname=wf_worker@%h --max-memory-per-child=1024000 &
wf_worker_pid=$!

celery -A worker beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler &
beat_pid=$!

# Wait for all to exit
wait $scan_worker_pid
wait $bh_worker_pid
wait $wf_worker_pid
wait $beat_pid
