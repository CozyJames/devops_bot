#!/bin/bash
rm -rf /var/lib/postgresql/data/*
until pg_isready -h db_master -p 5432 -U postgres; do
  echo "Waiting for master..."
  sleep 2
done
echo "Cloning..."
PGPASSWORD=secret pg_basebackup -h db_master -D /var/lib/postgresql/data -U repl_user -v -P -R -X stream
exec docker-entrypoint.sh postgres