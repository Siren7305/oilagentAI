# Windows one-click installer

`CAI-DAT-OIL-AGENT.bat` is the customer entry point. It launches
`Install-OilAgent.ps1`, elevates through UAC, installs Docker Desktop through
winget when necessary, provisions the all-in-one Compose project, bootstraps
n8n, and opens the loopback-only Oil Agent URL.

Runtime secrets are generated in `deploy/.env.oneclick`. n8n access details are
written to `LOCAL-ACCESS.txt`. Both paths are gitignored and must never be added
to a delivery archive. Credential import JSON is written only to the bootstrap
container's `/run/oil-installer` tmpfs.

The installer intentionally leaves Oil Agent Basic Auth empty because the
service binds to `127.0.0.1`. n8n still requires its generated owner account.

Validation without mutation:

```powershell
.\CAI-DAT-OIL-AGENT.bat -DryRun
```

The source workflows remain inactive and secret-free. The bootstrap container
renders stable workflow IDs in tmpfs, imports missing resources, publishes the
three Oil Agent workflows, and can be rerun without creating duplicates.
