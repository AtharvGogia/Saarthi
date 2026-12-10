import { describe, it, before, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import worker, { _resetTokenCache } from "../src/index.js";

const CLIENT_EMAIL = "saarthi-runner@test-project.iam.gserviceaccount.com";
const RUN_TOKEN = "super-secret-run-token-12345";
const PROJECT = "test-project";
const REGION = "asia-south1";
const JOB = "saarthi-refresh";

const RUN_URL = `https://run.googleapis.com/v2/projects/${PROJECT}/locations/${REGION}/jobs/${JOB}:run`;
const EXECUTIONS_URL = `https://run.googleapis.com/v2/projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions?pageSize=1`;
const OAUTH_URL = "https://oauth2.googleapis.com/token";

function toPem(pkcs8Buffer) {
  const b64 = Buffer.from(pkcs8Buffer).toString("base64");
  const lines = b64.match(/.{1,64}/g) ?? [];
  return `-----BEGIN PRIVATE KEY-----\n${lines.join("\n")}\n-----END PRIVATE KEY-----\n`;
}

function base64UrlToBuffer(str) {
  const padded = str.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (str.length % 4)) % 4);
  return Buffer.from(padded, "base64");
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("saarthi-refresh Cloudflare Worker", () => {
  let publicKey;
  let baseEnv;
  let originalFetch;

  before(async () => {
    const keyPair = await crypto.subtle.generateKey(
      {
        name: "RSASSA-PKCS1-v1_5",
        modulusLength: 2048,
        publicExponent: new Uint8Array([1, 0, 1]),
        hash: "SHA-256",
      },
      true,
      ["sign", "verify"],
    );
    publicKey = keyPair.publicKey;
    const pkcs8 = await crypto.subtle.exportKey("pkcs8", keyPair.privateKey);
    const saKey = JSON.stringify({
      type: "service_account",
      project_id: PROJECT,
      client_email: CLIENT_EMAIL,
      private_key: toPem(pkcs8),
    });

    baseEnv = {
      PROJECT,
      REGION,
      JOB,
      RUN_TOKEN,
      GCP_SA_KEY: saKey,
    };
  });

  beforeEach(() => {
    originalFetch = globalThis.fetch;
    _resetTokenCache();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("mints a valid RS256 JWT with expected claims and verifiable signature", async () => {
    let capturedAssertion = null;
    let capturedGrantType = null;

    globalThis.fetch = async (url, init = {}) => {
      if (url === OAUTH_URL) {
        const params = new URLSearchParams(init.body);
        capturedGrantType = params.get("grant_type");
        capturedAssertion = params.get("assertion");
        return jsonResponse({ access_token: "ya29.test-token", expires_in: 3600 });
      }
      if (url === RUN_URL) {
        return jsonResponse({
          name: `projects/${PROJECT}/locations/${REGION}/operations/op-1`,
          metadata: {
            name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-1`,
          },
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    const req = new Request("https://worker.example/run", {
      method: "POST",
      headers: { Authorization: `Bearer ${RUN_TOKEN}` },
    });
    const res = await worker.fetch(req, baseEnv);
    assert.equal(res.status, 200);

    assert.equal(capturedGrantType, "urn:ietf:params:oauth:grant-type:jwt-bearer");
    assert.ok(capturedAssertion, "expected JWT assertion to be sent");

    const parts = capturedAssertion.split(".");
    assert.equal(parts.length, 3, "JWT must have 3 dot-separated parts");

    const [headerB64, payloadB64, sigB64] = parts;
    const header = JSON.parse(base64UrlToBuffer(headerB64).toString("utf8"));
    const payload = JSON.parse(base64UrlToBuffer(payloadB64).toString("utf8"));

    assert.deepEqual(header, { alg: "RS256", typ: "JWT" });
    assert.equal(payload.iss, CLIENT_EMAIL);
    assert.equal(payload.scope, "https://www.googleapis.com/auth/cloud-platform");
    assert.equal(payload.aud, OAUTH_URL);
    assert.equal(typeof payload.iat, "number");
    assert.equal(payload.exp, payload.iat + 3600);

    const signingInput = new TextEncoder().encode(`${headerB64}.${payloadB64}`);
    const signatureBytes = base64UrlToBuffer(sigB64);
    const verified = await crypto.subtle.verify(
      "RSASSA-PKCS1-v1_5",
      publicKey,
      signatureBytes,
      signingInput,
    );
    assert.equal(verified, true, "JWT signature must verify with the public key");
  });

  it("enforces auth, methods, and routes on /run and calls Google :run", async () => {
    const calls = [];
    globalThis.fetch = async (url, init = {}) => {
      calls.push({ url, init });
      if (url === OAUTH_URL) {
        return jsonResponse({ access_token: "ya29.run-token", expires_in: 3600 });
      }
      if (url === RUN_URL) {
        return jsonResponse({
          name: `projects/${PROJECT}/locations/${REGION}/operations/op-2`,
          metadata: {
            name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-42`,
          },
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    // 401 without token
    const noAuth = await worker.fetch(
      new Request("https://worker.example/run", { method: "POST" }),
      baseEnv,
    );
    assert.equal(noAuth.status, 401);

    // 401 with wrong token
    const wrongAuth = await worker.fetch(
      new Request("https://worker.example/run", {
        method: "POST",
        headers: { Authorization: "Bearer wrong-token" },
      }),
      baseEnv,
    );
    assert.equal(wrongAuth.status, 401);

    // 405 for non-POST on /run
    const wrongMethod = await worker.fetch(
      new Request("https://worker.example/run", {
        method: "GET",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(wrongMethod.status, 405);

    // 404 for unknown path
    const notFound = await worker.fetch(
      new Request("https://worker.example/unknown", {
        method: "GET",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(notFound.status, 404);
    assert.equal(calls.length, 0, "no upstream calls should be made for rejected requests");

    // 200 with valid token
    const okRes = await worker.fetch(
      new Request("https://worker.example/run", {
        method: "POST",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(okRes.status, 200);
    const body = await okRes.json();
    assert.equal(
      body.name,
      `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-42`,
    );

    assert.equal(calls.length, 2);
    assert.equal(calls[0].url, OAUTH_URL);
    assert.equal(calls[1].url, RUN_URL);
    assert.equal(calls[1].init.method, "POST");
    assert.equal(calls[1].init.headers.Authorization, "Bearer ya29.run-token");
    assert.equal(calls[1].init.body, "{}");
  });

  it("caches the OAuth access token across consecutive runs", async () => {
    let oauthCalls = 0;
    let runCalls = 0;

    globalThis.fetch = async (url) => {
      if (url === OAUTH_URL) {
        oauthCalls++;
        return jsonResponse({ access_token: "ya29.cached-token", expires_in: 3600 });
      }
      if (url === RUN_URL) {
        runCalls++;
        return jsonResponse({
          metadata: {
            name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-${runCalls}`,
          },
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    const req1 = new Request("https://worker.example/run", {
      method: "POST",
      headers: { Authorization: `Bearer ${RUN_TOKEN}` },
    });
    const req2 = new Request("https://worker.example/run", {
      method: "POST",
      headers: { Authorization: `Bearer ${RUN_TOKEN}` },
    });

    const res1 = await worker.fetch(req1, baseEnv);
    const res2 = await worker.fetch(req2, baseEnv);

    assert.equal(res1.status, 200);
    assert.equal(res2.status, 200);
    assert.equal(oauthCalls, 1, "token exchange should only happen once");
    assert.equal(runCalls, 2, "job run should be called twice");
  });

  it("returns 502 when Google returns an error", async () => {
    globalThis.fetch = async (url) => {
      if (url === OAUTH_URL) {
        return jsonResponse({ access_token: "ya29.token", expires_in: 3600 });
      }
      if (url === RUN_URL) {
        return new Response(JSON.stringify({ error: { code: 403, message: "Permission denied" } }), {
          status: 403,
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    const res = await worker.fetch(
      new Request("https://worker.example/run", {
        method: "POST",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(res.status, 502);
    const body = await res.json();
    assert.ok(body.error);

    // OAuth token exchange failure also returns 502
    _resetTokenCache();
    globalThis.fetch = async (url) => {
      if (url === OAUTH_URL) {
        return new Response(JSON.stringify({ error: "invalid_grant" }), { status: 400 });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    const oauthErrRes = await worker.fetch(
      new Request("https://worker.example/run", {
        method: "POST",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(oauthErrRes.status, 502);
  });

  it("parses latest execution on GET /status", async () => {
    const calls = [];
    globalThis.fetch = async (url, init = {}) => {
      calls.push({ url, init });
      if (url === OAUTH_URL) {
        return jsonResponse({ access_token: "ya29.status-token", expires_in: 3600 });
      }
      if (url === EXECUTIONS_URL) {
        return jsonResponse({
          executions: [
            {
              name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-99`,
              createTime: "2026-11-01T20:30:00Z",
              completionTime: "2026-11-01T20:34:12Z",
              succeededCount: 1,
              failedCount: 0,
              conditions: [
                {
                  type: "Completed",
                  state: "CONDITION_SUCCEEDED",
                  message: "Execution completed successfully.",
                  lastTransitionTime: "2026-11-01T20:34:12Z",
                },
              ],
            },
          ],
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    // 401 without token
    const unauth = await worker.fetch(
      new Request("https://worker.example/status", { method: "GET" }),
      baseEnv,
    );
    assert.equal(unauth.status, 401);

    // 405 for POST on /status
    const wrongMethod = await worker.fetch(
      new Request("https://worker.example/status", {
        method: "POST",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(wrongMethod.status, 405);

    // 200 with valid token
    const res = await worker.fetch(
      new Request("https://worker.example/status", {
        method: "GET",
        headers: { Authorization: `Bearer ${RUN_TOKEN}` },
      }),
      baseEnv,
    );
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.deepEqual(data, {
      name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-99`,
      createTime: "2026-11-01T20:30:00Z",
      completionTime: "2026-11-01T20:34:12Z",
      succeededCount: 1,
      failedCount: 0,
      conditions: [
        {
          type: "Completed",
          state: "CONDITION_SUCCEEDED",
          message: "Execution completed successfully.",
        },
      ],
    });
    assert.equal(calls[1].url, EXECUTIONS_URL);
    assert.equal(calls[1].init.method, "GET");
  });

  it("starts the job from scheduled() and rethrows on failure", async () => {
    let runCalled = false;
    globalThis.fetch = async (url) => {
      if (url === OAUTH_URL) {
        return jsonResponse({ access_token: "ya29.cron-token", expires_in: 3600 });
      }
      if (url === RUN_URL) {
        runCalled = true;
        return jsonResponse({
          metadata: {
            name: `projects/${PROJECT}/locations/${REGION}/jobs/${JOB}/executions/exec-cron`,
          },
        });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    await worker.scheduled({ cron: "30 20 * * 0" }, baseEnv);
    assert.equal(runCalled, true);

    // Failure rethrows so the cron run is marked failed
    globalThis.fetch = async (url) => {
      if (url === RUN_URL) {
        return new Response("Internal error", { status: 500 });
      }
      throw new Error(`Unexpected URL: ${url}`);
    };

    await assert.rejects(() => worker.scheduled({ cron: "30 20 * * 0" }, baseEnv), /500/);
  });
});
