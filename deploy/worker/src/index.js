const OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token";
const CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform";
const JWT_GRANT_TYPE = "urn:ietf:params:oauth:grant-type:jwt-bearer";
const TOKEN_EXPIRY_BUFFER_MS = 60_000;

const encoder = new TextEncoder();

let cachedToken = null;

export function _resetTokenCache() {
  cachedToken = null;
}

class GoogleApiError extends Error {
  constructor(operation, status, body) {
    super(`Google ${operation} failed with status ${status}`);
    this.name = "GoogleApiError";
    this.operation = operation;
    this.status = status;
    this.body = body;
  }
}

function base64UrlEncodeBytes(bytes) {
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function base64UrlEncodeJson(value) {
  return base64UrlEncodeBytes(encoder.encode(JSON.stringify(value)));
}

function pemToDerBytes(pem) {
  const b64 = pem
    .replace(/-----BEGIN [A-Z0-9 ]+-----/g, "")
    .replace(/-----END [A-Z0-9 ]+-----/g, "")
    .replace(/\s+/g, "");
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

async function constantTimeEqual(a, b) {
  if (typeof a !== "string" || typeof b !== "string") {
    return false;
  }
  const [hashA, hashB] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(a)),
    crypto.subtle.digest("SHA-256", encoder.encode(b)),
  ]);
  const bytesA = new Uint8Array(hashA);
  const bytesB = new Uint8Array(hashB);
  let diff = 0;
  for (let i = 0; i < bytesA.length; i++) {
    diff |= bytesA[i] ^ bytesB[i];
  }
  return diff === 0;
}

async function isAuthorized(request, env) {
  const expected = env?.RUN_TOKEN;
  if (typeof expected !== "string" || expected.length === 0) {
    return false;
  }
  const authHeader = request.headers.get("Authorization");
  if (!authHeader || !authHeader.startsWith("Bearer ")) {
    return false;
  }
  const provided = authHeader.slice("Bearer ".length);
  if (provided.length === 0) {
    return false;
  }
  return constantTimeEqual(provided, expected);
}

async function createServiceAccountJwt(serviceAccount) {
  const now = Math.floor(Date.now() / 1000);
  const header = { alg: "RS256", typ: "JWT" };
  const payload = {
    iss: serviceAccount.client_email,
    scope: CLOUD_PLATFORM_SCOPE,
    aud: OAUTH_TOKEN_URL,
    iat: now,
    exp: now + 3600,
  };

  const signingInput = `${base64UrlEncodeJson(header)}.${base64UrlEncodeJson(payload)}`;
  const keyBytes = pemToDerBytes(serviceAccount.private_key);
  const privateKey = await crypto.subtle.importKey(
    "pkcs8",
    keyBytes,
    { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign(
    "RSASSA-PKCS1-v1_5",
    privateKey,
    encoder.encode(signingInput),
  );

  return `${signingInput}.${base64UrlEncodeBytes(new Uint8Array(signature))}`;
}

async function getAccessToken(env) {
  if (!env?.GCP_SA_KEY) {
    throw new Error("Missing GCP_SA_KEY secret");
  }
  const serviceAccount = JSON.parse(env.GCP_SA_KEY);
  const nowMs = Date.now();

  if (
    cachedToken &&
    cachedToken.clientEmail === serviceAccount.client_email &&
    nowMs < cachedToken.expiresAt
  ) {
    return cachedToken.token;
  }

  const assertion = await createServiceAccountJwt(serviceAccount);
  const body = new URLSearchParams({
    grant_type: JWT_GRANT_TYPE,
    assertion,
  });

  const response = await fetch(OAUTH_TOKEN_URL, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });

  if (!response.ok) {
    const errorBody = await response.text();
    console.error("Google OAuth token exchange failed", {
      status: response.status,
      body: errorBody,
    });
    throw new GoogleApiError("OAuth token exchange", response.status, errorBody);
  }

  const data = await response.json();
  const expiresInMs = Number(data.expires_in ?? 3600) * 1000;
  const ttlMs = Math.max(0, expiresInMs - TOKEN_EXPIRY_BUFFER_MS);
  cachedToken = {
    token: data.access_token,
    expiresAt: Date.now() + ttlMs,
    clientEmail: serviceAccount.client_email,
  };
  return cachedToken.token;
}

function jobBaseUrl(env) {
  const project = encodeURIComponent(env.PROJECT);
  const region = encodeURIComponent(env.REGION);
  const job = encodeURIComponent(env.JOB);
  return `https://run.googleapis.com/v2/projects/${project}/locations/${region}/jobs/${job}`;
}

async function startJob(env) {
  const accessToken = await getAccessToken(env);
  const url = `${jobBaseUrl(env)}:run`;

  const response = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: "{}",
  });

  if (!response.ok) {
    const errorBody = await response.text();
    console.error("Google Cloud Run job start failed", {
      status: response.status,
      body: errorBody,
    });
    throw new GoogleApiError("Cloud Run job start", response.status, errorBody);
  }

  const data = await response.json();
  const name = data?.metadata?.name ?? data?.name ?? null;
  return { name };
}

async function getLatestExecution(env) {
  const accessToken = await getAccessToken(env);
  const url = `${jobBaseUrl(env)}/executions?pageSize=1`;

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.text();
    console.error("Google Cloud Run status check failed", {
      status: response.status,
      body: errorBody,
    });
    throw new GoogleApiError("Cloud Run status check", response.status, errorBody);
  }

  const data = await response.json();
  const latest = Array.isArray(data?.executions) ? data.executions[0] : null;

  if (!latest) {
    return {
      name: null,
      createTime: null,
      completionTime: null,
      succeededCount: 0,
      failedCount: 0,
      conditions: [],
    };
  }

  const conditions = Array.isArray(latest.conditions)
    ? latest.conditions.map((c) => ({
        type: c.type ?? null,
        state: c.state ?? null,
        ...(c.message ? { message: c.message } : {}),
      }))
    : [];

  return {
    name: latest.name ?? null,
    createTime: latest.createTime ?? null,
    completionTime: latest.completionTime ?? null,
    succeededCount: latest.succeededCount ?? 0,
    failedCount: latest.failedCount ?? 0,
    conditions,
  };
}

function jsonResponse(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...extraHeaders,
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const { pathname } = url;

    if (pathname !== "/run" && pathname !== "/status") {
      return jsonResponse({ error: "Not found" }, 404);
    }

    if (pathname === "/run" && request.method !== "POST") {
      return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "POST" });
    }

    if (pathname === "/status" && request.method !== "GET") {
      return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "GET" });
    }

    if (!(await isAuthorized(request, env))) {
      return jsonResponse({ error: "Unauthorized" }, 401);
    }

    try {
      if (pathname === "/run") {
        const result = await startJob(env);
        return jsonResponse(result, 200);
      }

      const status = await getLatestExecution(env);
      return jsonResponse(status, 200);
    } catch (err) {
      if (err instanceof GoogleApiError) {
        return jsonResponse({ error: "Upstream Google API error" }, 502);
      }
      console.error("Worker request failed", { message: err?.message ?? String(err) });
      return jsonResponse({ error: "Internal error" }, 500);
    }
  },

  async scheduled(_controller, env) {
    try {
      const result = await startJob(env);
      console.log("Scheduled Cloud Run job started", { execution: result.name });
    } catch (err) {
      console.error("Scheduled Cloud Run job failed", {
        message: err?.message ?? String(err),
      });
      throw err;
    }
  },
};
