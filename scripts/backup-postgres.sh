#!/usr/bin/env sh
set -eu
mkdir -p backups
docker compose exec -T postgres pg_dump -U maven maven_fud | gzip > "backups/maven_fud-$(date +%F).sql.gz"
