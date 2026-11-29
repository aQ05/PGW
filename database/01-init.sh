#!/bin/bash
set -euo pipefail
psql --username "$POSTGRES_USER" --dbname postgres --set=ON_ERROR_STOP=1 \
  --set=b1="$DB_B1_PASSWORD" --set=secured="$DB_S_PASSWORD" --set=reader="$DB_READER_PASSWORD" <<'SQL'
CREATE ROLE pgw_b1 LOGIN PASSWORD :'b1';
CREATE ROLE pgw_s LOGIN PASSWORD :'secured';
CREATE ROLE pgw_reader LOGIN PASSWORD :'reader';
CREATE DATABASE pgw_baseline;
CREATE DATABASE pgw_secured;
REVOKE CONNECT ON DATABASE pgw_baseline FROM PUBLIC;
REVOKE CONNECT ON DATABASE pgw_secured FROM PUBLIC;
GRANT CONNECT ON DATABASE pgw_baseline TO pgw_b1,pgw_reader;
GRANT CONNECT ON DATABASE pgw_secured TO pgw_s,pgw_reader;
SQL
for database in pgw_baseline pgw_secured; do
  psql --username "$POSTGRES_USER" --dbname "$database" --set=ON_ERROR_STOP=1 \
    --file=/docker-entrypoint-initdb.d/common.sql.inc
done
psql --username "$POSTGRES_USER" --dbname pgw_baseline --set=ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE cards(id text PRIMARY KEY REFERENCES tx(id),pan text NOT NULL,cvv text NOT NULL);
GRANT USAGE ON SCHEMA public TO pgw_b1,pgw_reader;
GRANT SELECT,INSERT,UPDATE ON tx TO pgw_b1;
GRANT SELECT,INSERT ON cards TO pgw_b1;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pgw_reader;
SQL
psql --username "$POSTGRES_USER" --dbname pgw_secured --set=ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE vault(token text PRIMARY KEY,kid text NOT NULL,n text NOT NULL,ct text NOT NULL,wn text NOT NULL,wrapped_dek text NOT NULL);
CREATE TABLE nonces(merchant text NOT NULL,nonce text NOT NULL,ts bigint NOT NULL,PRIMARY KEY(merchant,nonce));
CREATE TABLE audit(seq bigint PRIMARY KEY,payload text NOT NULL,prev text NOT NULL,mac text NOT NULL);
GRANT USAGE ON SCHEMA public TO pgw_s,pgw_reader;
GRANT SELECT,INSERT,UPDATE ON tx TO pgw_s;
GRANT SELECT,INSERT ON vault,nonces,audit TO pgw_s;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pgw_reader;
SQL
