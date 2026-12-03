# Oil Agent deployment bundle

This directory is an isolated deployment project. It does not modify the existing n8n Compose file and never joins Watchtower.

For the local stack, `compose.local.yml` keeps Postgres and Oil App on
`oil-agent-local` and additionally attaches only `oil-app` to the existing
external network `taskkit-n8n_default` with DNS alias `oil-app`. Applying this
Compose change may recreate Oil App, but it does not recreate n8n or expose
PostgreSQL to that network. The local file overrides only the chat URL to
`http://n8n:5678/webhook/oil-agent-gemini`; tokens stay in the env file and
n8n Credential Store. Import/publish/restart of n8n remains a separate,
explicit rollout step.

To let an authenticated customer rotate the Gemini key from Oil Agent, set
`OIL_N8N_API_URL`, `OIL_GEMINI_CREDENTIAL_ID`, and a server-only
`OIL_N8N_API_KEY` limited to `credential:read` and `credential:update`. The
browser sends the Gemini key only to Oil Agent over HTTPS. Oil Agent validates
it against Google's Models API, writes it to the fixed n8n `googlePalmApi`
credential, immediately asks n8n to test the stored credential, and persists
only masked verification metadata. Do not place either API key in frontend
build variables, workflow JSON, screenshots, or delivery archives.

## Safe rollout order

1. Place the project at `/opt/oil-agent`, copy `.env.example` to `.env`, replace every placeholder, and run `chmod 600 .env`.
2. Provision the dedicated role/database with `postgres/provision.sql` while connected as a PostgreSQL administrator. Pass the real password as an ephemeral `psql` variable; do not save it in the repository.
3. Run `sh scripts/preflight.sh`. It stops when `/` has less than 10 GiB free or is 88% full or higher. It never prunes or deletes anything.
4. Run `sh scripts/deploy.sh`. It creates a timestamped Caddy/runtime backup before building and starting only `oil-app`.
5. Generate a random 24+ character viewer password. Put only its `caddy hash-password` output into a copy of `Caddyfile.snippet`, back up the live Caddyfile, include the snippet, validate, then reload Caddy.
6. Import the three JSON files from `../n8n-workflows`. Keep them inactive, bind the documented credentials, execute Historical Replay manually, inspect outputs, and only then activate Daily Live and Gemini Assistant.
7. Run `sh scripts/verify.sh`. Set `PUBLIC_OIL_URL=https://oil.minhlongtran.com` to also assert the unauthenticated 401 gate.

The scripts contain no delete, prune, `docker compose down`, or destructive Git command. Rollback stops the isolated service and optionally restores an explicitly selected Caddy backup; it preserves the database and all workflow history.

## Windows one-click local install

Customer Windows packages use `compose.oneclick.yml` through the root
`CAI-DAT-OIL-AGENT.bat`. This is a separate Compose project containing Oil
Agent, n8n `2.27.5`, and dedicated PostgreSQL services. The installer generates
`deploy/.env.oneclick` locally, imports credentials/workflows through an
ephemeral tmpfs bootstrap container, restarts n8n to register schedules and
webhooks, and binds both web UIs to `127.0.0.1`.

Oil Agent Basic Auth is deliberately disabled only in this loopback deployment.
n8n keeps its own owner login. See `../HUONG-DAN-CAI-DAT-1-CLICK.md` for the
customer procedure and the API-key boundary.
