#!/usr/bin/env bash
# Run the load test at several user counts against a stack that uses the FAKE model provider,
# sampling container CPU and memory and the database's open connections during each run.
#
# Usage (from the repository root, stack started with loadtest/docker-compose.loadtest.yml):
#   loadtest/run_levels.sh [user counts...]        default: 5 10 25 50
# Results go to loadtest/reports/<date>/: Locust's CSV and HTML reports and resources.csv per level.
set -euo pipefail

LEVELS=("${@:-5 10 25 50}")
DURATION=${DURATION:-4m}
HOST=${HOST:-http://localhost}
OUT="loadtest/reports/$(date +%Y-%m-%d)"
mkdir -p "$OUT"

sample_resources() {  # every 5 s: time, container, CPU, memory; and database connections
    echo "time,container,cpu,memory" > "$1"
    while true; do
        now=$(date +%H:%M:%S)
        docker stats --no-stream --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}}" | sed "s/^/$now,/" >> "$1"
        connections=$(docker exec pgvector psql -U postgres -At -c \
            "select count(*) from pg_stat_activity where datname = 'shopping_assistant'" 2>/dev/null || echo "?")
        echo "$now,postgres-connections,$connections," >> "$1"
        sleep 5
    done
}

for users in ${LEVELS[@]}; do
    echo "=== $users users for $DURATION"
    sample_resources "$OUT/u${users}_resources.csv" &
    sampler=$!
    uv run --group loadtest locust -f loadtest/locustfile.py --headless --host "$HOST" \
        --users "$users" --spawn-rate "$(( users > 10 ? users / 10 : 1 ))" --run-time "$DURATION" \
        --csv "$OUT/u${users}" --html "$OUT/u${users}.html" --only-summary 2>&1 | tee "$OUT/u${users}_locust.log" | tail -25
    kill "$sampler" 2>/dev/null || true
    sleep 20  # let in-flight work drain before the next level
done
