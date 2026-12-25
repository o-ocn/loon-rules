/**
 * Cloudflare Pages Function: POST /api/unlock (loon.rules.o-ous.com)
 * - Zero hardcoded vault ciphertexts or tokens in public Git repository
 * - All vault parameters read strictly from Cloudflare Pages Secrets (env)
 * - Strict CORS origin allowlist & fail-closed 503 if secrets are missing
 */

const ALLOWED_HOSTS = new Set([
  "loon.rules.o-ous.com",
  "loon-rules-ctp.pages.dev"
]);
const ALLOWED_ORIGINS = new Set([
  "https://loon.rules.o-ous.com",
  "https://loon-rules-ctp.pages.dev"
]);
const RATE_LIMIT_WINDOW_SEC = 300;
const MAX_FAILED_ATTEMPTS = 5;
const MAX_BODY_BYTES = 1024;
const MAX_PASSWORD_LEN = 128;

function isValidHex(str, minBytes = 1) {
  return typeof str === "string" && str.length >= minBytes * 2 && str.length % 2 === 0 && /^[0-9a-fA-F]+$/.test(str);
}

async function readJsonWithLimit(request, maxBytes) {
  const cl = request.headers.get("Content-Length");
  if (cl !== null) {
    const n = Number(cl);
    if (!Number.isFinite(n) || n < 0) return { ok: false, status: 400, error: "请求格式无效" };
    if (n > maxBytes) return { ok: false, status: 413, error: "请求体超出长度限制" };
  }
  if (!request.body) return { ok: false, status: 400, error: "请求格式无效" };
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (!value || value.byteLength === 0) continue;
      if (total + value.byteLength > maxBytes) {
        try { await reader.cancel("Payload Too Large"); } catch (_) {}
        return { ok: false, status: 413, error: "请求体超出长度限制" };
      }
      chunks.push(value);
      total += value.byteLength;
    }
  } catch (_) {
    try { await reader.cancel("Read error"); } catch (_) {}
    return { ok: false, status: 400, error: "请求格式无效" };
  }
  const merged = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.byteLength; }
  try {
    return { ok: true, body: JSON.parse(new TextDecoder().decode(merged)) };
  } catch (_) {
    return { ok: false, status: 400, error: "请求格式无效" };
  }
}

function getRateKey(ip) {
  return new Request(`https://rate-limit.internal/loon-unlock/${encodeURIComponent(String(ip || "anonymous").slice(0, 128))}`);
}

async function readFailures(ip) {
  if (typeof caches === "undefined" || !caches.default) return 0;
  try {
    const hit = await caches.default.match(getRateKey(ip));
    if (!hit) return 0;
    const data = await hit.json();
    return Number.isFinite(Number(data && data.count)) ? Number(data.count) : 0;
  } catch (_) {
    return 0;
  }
}

async function writeFailures(ip, count, waitUntil) {
  if (typeof caches === "undefined" || !caches.default) return;
  try {
    const key = getRateKey(ip);
    const task = count <= 0
      ? caches.default.delete(key).catch(() => {})
      : caches.default.put(
          key,
          new Response(JSON.stringify({ count, ts: Date.now() }), {
            headers: {
              "Content-Type": "application/json",
              "Cache-Control": `public, max-age=${RATE_LIMIT_WINDOW_SEC}`
            }
          })
        ).catch(() => {});
    if (typeof waitUntil === "function") waitUntil(task);
    else await task;
  } catch (_) {}
}

function hexToBytes(hex) {
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < hex.length; i += 2) {
    bytes[i / 2] = parseInt(hex.substring(i, i + 2), 16);
  }
  return bytes;
}

function buildHeaders(request, contentType = "application/json; charset=utf-8") {
  const headers = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "X-Content-Type-Options": "nosniff",
    "Vary": "Origin"
  };
  if (contentType) {
    headers["Content-Type"] = contentType;
  }
  const origin = request.headers.get("Origin");
  if (origin && ALLOWED_ORIGINS.has(origin)) {
    headers["Access-Control-Allow-Origin"] = origin;
  }
  return headers;
}

async function unlockVault(password, env) {
  const saltHex = env && env.VAULT_SALT_HEX;
  const ivHex = env && env.VAULT_IV_HEX;
  const cipherHex = env && env.VAULT_CIPHER_WITH_TAG_HEX;
  if (!saltHex || !ivHex || !cipherHex) {
    const err = new Error("Vault secrets not configured");
    err.code = "MISCONFIGURED";
    throw err;
  }

  const enc = new TextEncoder();
  const keyMaterial = await crypto.subtle.importKey(
    "raw",
    enc.encode(password),
    { name: "PBKDF2" },
    false,
    ["deriveKey"]
  );

  const key = await crypto.subtle.deriveKey(
    {
      name: "PBKDF2",
      salt: hexToBytes(saltHex),
      iterations: 100000,
      hash: "SHA-256"
    },
    keyMaterial,
    { name: "AES-GCM", length: 256 },
    false,
    ["decrypt"]
  );

  const decrypted = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: hexToBytes(ivHex) },
    key,
    hexToBytes(cipherHex)
  );

  return new TextDecoder().decode(decrypted);
}

export async function onRequestOptions(context) {
  const headers = buildHeaders(context.request, null);
  headers["Access-Control-Allow-Methods"] = "POST, OPTIONS";
  headers["Access-Control-Allow-Headers"] = "Content-Type";
  headers["Access-Control-Max-Age"] = "86400";
  return new Response(null, { status: 204, headers });
}

export async function onRequestPost(context) {
  const { request, env, waitUntil } = context;
  const url = new URL(request.url);
  const baseHeaders = buildHeaders(request);

  if (
    !env ||
    !isValidHex(env.VAULT_SALT_HEX, 8) ||
    !isValidHex(env.VAULT_IV_HEX, 12) ||
    !isValidHex(env.VAULT_CIPHER_WITH_TAG_HEX, 16)
  ) {
    return new Response(
      JSON.stringify({ success: false, error: "解锁服务尚未配置完整凭据" }),
      { status: 503, headers: baseHeaders }
    );
  }

  const clientIP = request.headers.get("CF-Connecting-IP") || "anonymous";
  const failCount = await readFailures(clientIP);
  if (failCount >= MAX_FAILED_ATTEMPTS) {
    return new Response(
      JSON.stringify({ success: false, error: "密码尝试次数过多，请 5 分钟后再试" }),
      { status: 429, headers: { ...baseHeaders, "Retry-After": String(RATE_LIMIT_WINDOW_SEC) } }
    );
  }

  try {
    const parsed = await readJsonWithLimit(request, MAX_BODY_BYTES);
    if (!parsed.ok) {
      return new Response(
        JSON.stringify({ success: false, error: parsed.error }),
        { status: parsed.status, headers: baseHeaders }
      );
    }
    const body = parsed.body;
    const password = typeof body?.password === "string" ? body.password.trim() : "";
    const client = typeof body?.client === "string" ? body.client.toLowerCase() : "";

    if (!password) {
      return new Response(
        JSON.stringify({ success: false, error: "请输入访问密码" }),
        { status: 400, headers: baseHeaders }
      );
    }
    if (password.length > MAX_PASSWORD_LEN) {
      return new Response(
        JSON.stringify({ success: false, error: "访问密码长度超出限制" }),
        { status: 400, headers: baseHeaders }
      );
    }

    let token;
    try {
      token = await unlockVault(password, env);
      await writeFailures(clientIP, 0, waitUntil);
    } catch (authErr) {
      if (authErr && authErr.code === "MISCONFIGURED") {
        return new Response(
          JSON.stringify({ success: false, error: "解锁服务尚未配置完整凭据" }),
          { status: 503, headers: baseHeaders }
        );
      }
      await writeFailures(clientIP, failCount + 1, waitUntil);
      return new Response(
        JSON.stringify({ success: false, error: "访问密码错误，请核对后重试" }),
        { status: 401, headers: baseHeaders }
      );
    }

    let subFile = "clash.yaml";
    let subUrl = "";
    let importUrl = "";
    let configUrl = "";
    let configImportUrl = "";

    // Accept forwarded host only from our strict allowlist.
    const forwardedHost = (request.headers.get("x-forwarded-host") || "").toLowerCase();
    const host = ALLOWED_HOSTS.has(forwardedHost)
      ? forwardedHost
      : (ALLOWED_HOSTS.has(url.hostname.toLowerCase()) ? url.hostname.toLowerCase() : "loon.rules.o-ous.com");

    if (client === "loon" || host.startsWith("loon.")) {
      subFile = "loon.txt";
      subUrl = `https://${host}/sub/${token}/${subFile}`;
      importUrl = `loon://import?nodelist=${encodeURIComponent(subUrl)}`;
      configUrl = `https://${host}/sub/${token}/loon.conf`;
      configImportUrl = `loon://import?configuration=${encodeURIComponent(configUrl)}`;
    } else {
      subFile = "clash.yaml";
      subUrl = `https://${host}/sub/${token}/${subFile}`;
      importUrl = `clash://install-config?url=${encodeURIComponent(subUrl)}&name=o.o`;
    }

    const payload = {
      success: true,
      client: client || "clash",
      subscription_url: subUrl,
      import_url: importUrl
    };

    if (configUrl) {
      payload.config_url = configUrl;
      payload.config_import_url = configImportUrl;
    }

    return new Response(JSON.stringify(payload), { status: 200, headers: baseHeaders });
  } catch (_err) {
    return new Response(
      JSON.stringify({ success: false, error: "请求处理失败" }),
      { status: 500, headers: baseHeaders }
    );
  }
}
