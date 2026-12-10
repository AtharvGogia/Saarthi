// Serves the built frontend and forwards /api/* to the backend on Cloud Run.
// The backend refuses requests without X-Proxy-Secret, so it is only usable through
// here, and X-Client-IP (from Cloudflare's CF-Connecting-IP) is the address its rate
// limits use. Model API keys never leave the backend.

const ROUTES = {
  "/api/chat": ["POST"],
  "/api/chat/stream": ["POST"],
  "/api/recommend": ["POST"],
  "/api/tts": ["POST"],
  "/api/health": ["GET"],
};

// Only these request headers are passed on; everything else (cookies, spoofed
// X-Client-IP / X-Proxy-Secret, ...) is dropped.
const FORWARD_HEADERS = ["content-type", "content-length", "accept", "accept-language"];

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/api/")) return env.ASSETS.fetch(request);

    const methods = ROUTES[url.pathname];
    if (!methods) return json({ detail: "Not found." }, 404);
    if (!methods.includes(request.method)) return json({ detail: "Method not allowed." }, 405);

    const headers = new Headers();
    for (const name of FORWARD_HEADERS) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    headers.set("X-Proxy-Secret", env.PROXY_SECRET);
    headers.set("X-Client-IP", request.headers.get("CF-Connecting-IP") || "");

    const target = env.BACKEND_URL.replace(/\/$/, "") + url.pathname.slice(4) + url.search;
    try {
      const upstream = await fetch(target, {
        method: request.method,
        headers,
        body: request.method === "GET" ? undefined : request.body,
        redirect: "manual",
      });
      const out = new Headers(upstream.headers);
      out.delete("set-cookie");
      return new Response(upstream.body, { status: upstream.status, headers: out });
    } catch (err) {
      console.log(`Backend unreachable: ${err}`);
      return json({ detail: "Saarthi is unavailable right now. Please try again shortly." }, 502);
    }
  },
};

function json(body, status) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}
