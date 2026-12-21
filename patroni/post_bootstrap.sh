#!/bin/bash
# Called by Patroni once, right after the cluster is created on the first primary.
# $1 is a superuser connection string. Replicas get these objects through replication.
set -euo pipefail

psql "$1" -v ON_ERROR_STOP=1 \
  -v app_user="$APP_DB_USER" \
  -v app_password="$APP_DB_PASSWORD" \
  -v app_db="$APP_DB_NAME" <<'SQL'
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password';
CREATE DATABASE :"app_db" OWNER :"app_user";
SQL
