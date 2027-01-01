export const config = {
  api: {
    bodyParser: false,
  },
};

const UPSTREAMS = [
  { prefix: "/api/auth", origin: "https://auth-service-production-9973ac5c.up.railway.app" },
  { prefix: "/api/users", origin: "https://auth-service-production-9973ac5c.up.railway.app" },
  { prefix: "/api/org", origin: "https://auth-service-production-9973ac5c.up.railway.app" },
  { prefix: "/api/settings", origin: "https://auth-service-production-9973ac5c.up.railway.app" },
  { prefix: "/api/departments", origin: "https://queue-service-production-49d72c88.up.railway.app" },
  { prefix: "/api/tokens", origin: "https://queue-service-production-49d72c88.up.railway.app" },
  { prefix: "/api/documents", origin: "https://queue-service-production-49d72c88.up.railway.app" },
  { prefix: "/api/notifications", origin: "https://notification-service-production-119c38d3.up.railway.app" },
  { prefix: "/api/ai", origin: "https://quelorax-ai-service-production.up.railway.app" },
];

async function readRawBody(req) {
  const chunks = [];
  for await (const chunk of req) {
    chunks.push(typeof chunk === "string" ? Buffer.from(chunk) : chunk);
  }
  return Buffer.concat(chunks);
}

export default async function handler(req, res) {
  try {
    const incomingUrl = new URL(req.url || "/api/proxy", "https://localhost");
    const subPath = incomingUrl.searchParams.get("__path") || "";
    incomingUrl.searchParams.delete("__path");

    const apiPath = `/api/${subPath.replace(/^\/+/, "")}`;
    const match = UPSTREAMS.find((u) => apiPath === u.prefix || apiPath.startsWith(`${u.prefix}/`));
    if (!match) {
      res.status(404).json({ message: `Unknown API route: ${apiPath}` });
      return;
    }

    const qs = incomingUrl.searchParams.toString();
    const targetUrl = `${match.origin}${apiPath}${qs ? `?${qs}` : ""}`;

    const headers = {};
    for (const key of ["authorization", "content-type", "accept"]) {
      if (req.headers[key]) headers[key] = req.headers[key];
    }

    const hasBody = req.method !== "GET" && req.method !== "HEAD";
    const body = hasBody ? await readRawBody(req) : undefined;

    const upstream = await fetch(targetUrl, {
      method: req.method,
      headers,
      body: hasBody && body.length > 0 ? body : undefined,
    });

    res.status(upstream.status);
    const contentType = upstream.headers.get("content-type");
    if (contentType) res.setHeader("content-type", contentType);

    const buf = Buffer.from(await upstream.arrayBuffer());
    res.send(buf);
  } catch (err) {
    res.status(502).json({ message: `Proxy error: ${err?.message || "Upstream unreachable"}` });
  }
}
