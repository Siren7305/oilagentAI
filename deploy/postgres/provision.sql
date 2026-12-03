\set ON_ERROR_STOP on

-- Run with psql variables; never put the real password in this file:
-- psql -v oil_database=oil_agent -v oil_user=oil_agent -v oil_password='...' -f provision.sql
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'oil_user', :'oil_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'oil_user')
\gexec

SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', :'oil_user', :'oil_password')
\gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'oil_database', :'oil_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'oil_database')
\gexec

\connect :oil_database
REVOKE ALL ON DATABASE :oil_database FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE :oil_database TO :oil_user;
GRANT USAGE, CREATE ON SCHEMA public TO :oil_user;

-- The FastAPI service owns its tables and creates/updates them through SQLAlchemy migrations.
