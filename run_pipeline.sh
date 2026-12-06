#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

echo "=== PREPARING JDBC DRIVER ==="

./scripts/download_driver.sh

echo "=== STARTING DOCKER SERVICES ==="

docker compose up -d --wait

echo "=== CREATING POSTGRESQL TABLE ==="

docker compose exec -T postgres psql \
    -U postgres \
    -d bigdata \
    -v ON_ERROR_STOP=1 \
    < sql/01_create_mock_data.sql

echo "=== CREATING KAFKA TOPIC ==="

docker compose exec -T kafka kafka-topics \
    --bootstrap-server kafka:29092 \
    --create \
    --if-not-exists \
    --topic pet-sales \
    --partitions 1 \
    --replication-factor 1

echo "=== WAITING FOR NIFI ==="

ready=0

for attempt in $(seq 1 90)
do
    status=$(curl -ksS \
        -o /dev/null \
        -w "%{http_code}" \
        https://localhost:8443/nifi/ \
        || true)

    if [ "$status" = "200" ]; then
        ready=1
        break
    fi

    sleep 3
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: NiFi is not ready"
    exit 1
fi

echo "=== PREPARING ERROR STORAGE ==="

docker compose exec -T nifi \
    mkdir -p /opt/nifi/nifi-current/failed

echo "=== RESTORING NIFI FLOW ==="

python3 scripts/import_nifi.py

echo "=== BUILDING KAFKA PRODUCER ==="

docker compose --profile producer build producer

echo "=== STREAMING SOURCE DATA ==="

docker compose --profile producer run --rm \
    -e MAX_ROWS=0 \
    producer

echo "=== WAITING FOR DATA PROCESSING ==="

ready=0

for attempt in $(seq 1 120)
do
    rows=$(docker compose exec -T postgres psql \
        -U postgres \
        -d bigdata \
        -Atc "SELECT COUNT(*) FROM public.mock_data;")

    offsets=$(docker compose exec -T kafka \
        kafka-consumer-groups \
        --bootstrap-server kafka:29092 \
        --describe \
        --group bigdatanifi-postgres 2>/dev/null \
        || true)

    lag=$(printf '%s\n' "$offsets" \
        | awk '$1=="bigdatanifi-postgres" &&
               $2=="pet-sales" {print $6}')

    echo "Rows: $rows; Kafka lag: ${lag:-unknown}"

    if [ "$rows" = "10000" ] &&
       [ "$lag" = "0" ]; then
        ready=1
        break
    fi

    sleep 3
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: Data processing incomplete"
    exit 1
fi

echo "=== CREATING ANALYTICAL VIEWS ==="

for file in sql/0[2-7]_*.sql
do
    echo "Executing $file"

    docker compose exec -T postgres psql \
        -U postgres \
        -d bigdata \
        -v ON_ERROR_STOP=1 \
        < "$file"
done

echo "=== VALIDATING SOURCE DATA ==="

python3 validation/validate_data.py

echo "=== VALIDATING DATA MARTS ==="

python3 validation/validate_marts.py

echo "=== CHECKING ERROR FILES ==="

errors=$(docker compose exec -T nifi \
    sh -c 'find /opt/nifi/nifi-current/failed -type f | wc -l' \
    | tr -d '[:space:]')

if [ "$errors" != "0" ]; then
    echo "ERROR: $errors failed files found"
    exit 1
fi

echo "=== CHECKING METABASE ==="

ready=0

for attempt in $(seq 1 90)
do
    if curl -fsS \
        http://localhost:3000/api/health \
        > /dev/null 2>&1
    then
        ready=1
        break
    fi

    sleep 3
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: Metabase is not ready"
    exit 1
fi

echo ""
echo "=== PIPELINE COMPLETED SUCCESSFULLY ==="
echo "NiFi: https://localhost:8443/nifi"
echo "Metabase: http://localhost:3000"
echo ""
echo "To restore dashboards after initial Metabase setup:"
echo "python3 metabase/import_dashboards.py"
