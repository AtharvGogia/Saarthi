# Deployment

Live at **https://saarthi.atharvgogia.in**.

```
browser ──► Cloudflare Worker "saarthi-web" (deploy/web)
              ├─ static frontend (frontend/dist)
              └─ /api/* ──► Cloud Run service "saarthi-api" (asia-south1)
                            adds X-Proxy-Secret and X-Client-IP; the backend refuses
                            requests without the secret, so it is only usable through here

Cloudflare Worker "saarthi-refresh" (deploy/worker)
  cron, Monday 02:00 IST ──► Cloud Run job "saarthi-refresh" (asia-south1)
                               sync documents → rebuild index → publish → switch service
                               → re-extract changed schemes into review/ (never auto-published)
```

Google Cloud project `saarthi-gov-schemes`, region `asia-south1` (Mumbai, so the
document sync runs from India).

| Resource | Purpose |
|---|---|
| Cloud Run service `saarthi-api` | The API. Scales to zero, at most 1 instance (chat history and rate limits are per instance) |
| Cloud Run job `saarthi-refresh` | Weekly refresh (`backend/refresh.py`) |
| Bucket `saarthi-gov-schemes-data` | `versions/<v>/` served data, `CURRENT`, `state/` job working set, `review/<v>/` re-extracted records |
| Artifact Registry `saarthi` | Container image (one image for service and job) |
| Secret Manager | `openrouter-api-key` (key with a credit limit), `nim-api-key`, `proxy-secret`, `refresh-run-token` |
| Service accounts | `saarthi-api` (read bucket, secrets), `saarthi-refresh` (bucket, secrets, update the service), `saarthi-trigger` (run and view the job only; key held by the Worker) |
| Budget | ₹400/month alert on the project |

## Costs

Everything idles at or near zero: Cloud Run scales to zero and its free tier covers light
traffic, the bucket holds about 120 MB, the Workers and static assets are on Cloudflare's
free plan. The real spend is model calls (DeepSeek answers, bge-m3 embeddings, weekly
re-extraction of changed schemes), capped by the OpenRouter key's credit limit and by
`DAILY_CHAT_LIMIT` (in memory, so it resets when the instance scales to zero).

## Common tasks

```bash
P=saarthi-gov-schemes; R=asia-south1
IMG=asia-south1-docker.pkg.dev/$P/saarthi/saarthi

# Ship backend code: build, push, roll out (service and job use the same image)
docker build -t $IMG:vN . && docker push $IMG:vN
gcloud run services update saarthi-api --image=$IMG:vN --region=$R --project=$P
gcloud run jobs update saarthi-refresh --image=$IMG:vN --region=$R --project=$P

# Ship the frontend
cd frontend && npm run build && cd ../deploy/web && npx wrangler deploy

# Run the refresh now (or POST /run to the saarthi-refresh Worker with the run token)
gcloud run jobs execute saarthi-refresh --region=$R --project=$P
gcloud run jobs execute saarthi-refresh --region=$R --project=$P --args="refresh.py,--force,--reextract=kcc"

# Review re-extracted records, approve, publish (needs DATA_BUCKET etc. in the environment)
gcloud storage ls gs://$P-data/review/
DATA_BUCKET=$P-data GCP_PROJECT=$P python backend/apply_review.py <version>

# See or roll back the served data version
gcloud storage cat gs://$P-data/CURRENT
DATA_BUCKET=$P-data GCP_PROJECT=$P python backend/cloud_data.py switch <older version>

# Logs
gcloud run services logs read saarthi-api --region=$R --project=$P --limit=50
```

The run token for the refresh Worker: `gcloud secrets versions access latest --secret=refresh-run-token --project=$P`.

## Known gaps

- `pmkisan.gov.in` chains to GoDaddy's new root, which Linux trust stores do not include
  yet, and `pmfby.gov.in` refuses automated downloads. The job keeps the last good copy of
  those documents; refresh them by running `python backend/sync_sources.py` on Windows and
  uploading `data/schemes` to `state/`.
- Chat history and rate limits live in the single instance's memory.
