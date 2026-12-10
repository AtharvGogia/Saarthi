# Saarthi Refresh Worker

Cloudflare Worker that triggers the weekly Saarthi Google Cloud Run Job on a cron schedule (Sunday 20:30 UTC / Monday 02:00 IST) and exposes authenticated HTTP endpoints for manual runs and status checks.

## Configuration

Plain variables in `wrangler.jsonc`:
- `PROJECT`: Google Cloud project ID (replace `REPLACE_ME` before deploying)
- `REGION`: Cloud Run region (default `asia-south1`)
- `JOB`: Cloud Run Job name (default `saarthi-refresh`)

Secrets (never committed to git):
- `GCP_SA_KEY`: full JSON key for a Google Cloud service account with permission to run and inspect the Cloud Run Job (`roles/run.invoker` / `roles/run.developer`)
- `RUN_TOKEN`: random bearer token used to authenticate requests to `/run` and `/status`

Set secrets using the Cloudflare CLI (`wrangler secret put <NAME>`) from `deploy/worker/` or via the Cloudflare dashboard under the Worker's Settings > Variables and Secrets.

## Manual usage

Trigger a run:

```sh
curl -X POST https://<worker-host>/run \
  -H "Authorization: Bearer <RUN_TOKEN>"
```

Check the latest execution status:

```sh
curl https://<worker-host>/status \
  -H "Authorization: Bearer <RUN_TOKEN>"
```

## Tests

```sh
node --test deploy/worker/test/index.test.mjs
```
