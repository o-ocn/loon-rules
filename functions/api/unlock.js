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

  if (!env || !env.VAULT_SALT_HEX || !env.VAULT_IV_HEX || !env.VAULT_CIPHER_WITH_TAG_HEX) {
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
    const body = await request.json();
    const password = typeof body?.password === "string" ? body.password.trim() : "";
    const client = typeof body?.client === "string" ? body.client.toLowerCase() : "";

    if (!password) {
      return new Response(
        JSON.stringify({ success: false, error: "请输入访问密码" }),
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
