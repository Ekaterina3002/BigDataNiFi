#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

mkdir -p nifi/drivers

DRIVER="nifi/drivers/postgresql-42.7.5.jar"

if [ ! -s "$DRIVER" ]; then

    echo "Downloading PostgreSQL JDBC driver"

    curl -fL --retry 3 \
        https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.5/postgresql-42.7.5.jar \
        -o "$DRIVER.tmp"

    mv "$DRIVER.tmp" "$DRIVER"

fi

unzip -tq "$DRIVER"

echo "=== JDBC DRIVER READY ==="
