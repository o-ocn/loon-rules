const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function load(relative, overrides = {}) {
  const source = fs.readFileSync(path.join(__dirname, '..', 'functions', relative), 'utf8');
  const context = vm.createContext({ Request, Response, Headers, URL, TextEncoder, TextDecoder, Uint8Array,
    crypto: require('node:crypto').webcrypto, ...overrides });
  vm.runInContext(source.replaceAll('export async function ', 'async function '), context);
  return context;
}

const SYNTHETIC_ENV = {
  VAULT_SALT_HEX: '00112233445566778899aabbccddeeff',
  VAULT_IV_HEX: '00112233445566778899aabb',
  VAULT_CIPHER_WITH_TAG_HEX: '00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff'
};

test('subscription proxy permits only the intended methods, files and two-part paths', async () => {
  let calls = 0;
  const proxy = load('sub/[[catchall]].js', { fetch: async () => { calls++; return new Response('fixture'); } });
  for (const [parts, method, search] of [
    [['fixture-token-0001', 'other.txt'], 'GET', ''],
    [['fixture-token-0001', 'loon.txt', 'extra'], 'GET', ''],
    [['..', 'loon.txt'], 'GET', ''],
    [['fixture-token-0001', 'loon.txt'], 'POST', ''],
    [['fixture-token-0001', 'loon.txt'], 'GET', '?unexpected=1'],
  ]) {
    const response = await proxy.onRequest({ request: new Request('https://loon.rules.o-ous.com/sub/fixture' + search, { method }), params: { catchall: parts } });
    assert.ok([404, 405].includes(response.status));
  }
  assert.equal(calls, 0);
});

test('subscription proxy drops credentials and redirects and prevents private response caching', async () => {
  let redirects = false;
  const proxy = load('sub/[[catchall]].js', { fetch: async (url, options) => {
    assert.equal(new URL(url).pathname, '/fixture-token-0001/loon.txt');
    assert.equal(options.headers.has('Cookie'), false);
    assert.equal(options.headers.has('Authorization'), false);
    assert.equal(options.redirect, 'manual');
    return redirects ? new Response(null, { status: 302, headers: { Location: 'https://outside.invalid/' } })
      : new Response('fixture', { headers: { 'Set-Cookie': 'fixture', 'Subscription-Userinfo': 'fixture', 'Cache-Control': 'public' } });
  } });
  const context = { request: new Request('https://loon.rules.o-ous.com/sub/fixture', { headers: { Cookie: 'fixture', Authorization: 'fixture' } }), params: { catchall: ['fixture-token-0001', 'loon.txt'] } };
  const response = await proxy.onRequest(context);
  assert.equal(response.status, 200);
  assert.equal(await response.text(), 'fixture');
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
  assert.equal(response.headers.has('Set-Cookie'), false);
  assert.equal(response.headers.get('Subscription-Userinfo'), 'fixture');
  redirects = true;
  assert.equal((await proxy.onRequest(context)).status, 502);
});

test('unlock fails closed with 503 when vault secrets are missing from env', async () => {
  const unlock = load('api/unlock.js');
  const fixtureInput = 'test';
  const response = await unlock.onRequestPost({
    request: new Request('https://loon.rules.o-ous.com/api/unlock', { method: 'POST', body: JSON.stringify({ password: fixtureInput }) }),
    env: {}
  });
  assert.equal(response.status, 503);
  assert.match(response.headers.get('Cache-Control') || '', /no-store/);
});

test('unlock rejects empty input and wrong passwords without releasing a subscription', async () => {
  const unlock = load('api/unlock.js', { crypto: { subtle: { importKey: async () => { throw new Error('fixture failure'); } } } });
  for (const [value, status] of [['', 400], ['deliberately-invalid-fixture', 401]]) {
    const response = await unlock.onRequestPost({
      request: new Request('https://loon.rules.o-ous.com/api/unlock', { method: 'POST', body: JSON.stringify({ password: value }) }),
      env: SYNTHETIC_ENV
    });
    assert.equal(response.status, status);
    assert.equal((await response.json()).subscription_url, undefined);
    assert.match(response.headers.get('Cache-Control') || '', /no-store/);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'), null);
  }
});

test('unlock does not trust arbitrary forwarded hosts; happy path uses synthetic crypto only and restricts CORS', async () => {
  const unlock = load('api/unlock.js', { crypto: { subtle: {
    importKey: async () => ({}), deriveKey: async () => ({}),
    decrypt: async () => new TextEncoder().encode('fixture-token-0001'),
  } } });
  for (const forwarded of ['outside.invalid', 'loon.rules.o-ous.com']) {
    const fixturePassword = 'fixture';
    const response = await unlock.onRequestPost({
      request: new Request('https://loon-rules-ctp.pages.dev/api/unlock', {
        method: 'POST',
        headers: { 'x-forwarded-host': forwarded, 'Origin': 'https://loon.rules.o-ous.com' },
        body: JSON.stringify({ password: fixturePassword, client: 'loon' }),
      }),
      env: SYNTHETIC_ENV
    });
    const data = await response.json();
    assert.equal(response.status, 200);
    assert.equal(new URL(data.subscription_url).hostname, forwarded === 'outside.invalid' ? 'loon-rules-ctp.pages.dev' : forwarded);
    assert.ok(data.import_url.startsWith('loon://import?nodelist='));
    assert.ok(data.config_url.endsWith('/loon.conf'));
    assert.ok(data.config_import_url.startsWith('loon://import?configuration='));
    assert.match(response.headers.get('Cache-Control') || '', /no-store/);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'), 'https://loon.rules.o-ous.com');
  }

  // Untrusted origin receives no ACAO header
  const clashFixtureInput = 'fixture';
  const untrusted = await unlock.onRequestPost({
    request: new Request('https://loon-rules-ctp.pages.dev/api/unlock', {
      method: 'POST',
      headers: { 'Origin': 'https://evil.example' },
      body: JSON.stringify({ password: clashFixtureInput, client: 'clash' }),
    }),
    env: SYNTHETIC_ENV
  });
  assert.equal(untrusted.status, 200);
  assert.equal(untrusted.headers.get('Access-Control-Allow-Origin'), null);
  const clashData = await untrusted.json();
  assert.ok(clashData.import_url.startsWith('clash://install-config?url='));
});

test('unlock enforces per-IP failure rate limit directly inside Pages Function', async () => {
  const store = new Map();
  const mockCaches = {
    default: {
      match: async (req) => {
        const hit = store.get(req.url);
        return hit ? hit.clone() : undefined;
      },
      put: async (req, res) => { store.set(req.url, res.clone()); },
      delete: async (req) => { store.delete(req.url); }
    }
  };
  const unlock = load('api/unlock.js', {
    caches: mockCaches,
    crypto: { subtle: { importKey: async () => { throw new Error('bad key'); } } }
  });
  const badInput = 'invalid-attempt';
  for (let i = 0; i < 5; i++) {
    const r = await unlock.onRequestPost({
      request: new Request('https://loon-rules-ctp.pages.dev/api/unlock', {
        method: 'POST',
        headers: { 'CF-Connecting-IP': '198.51.100.42' },
        body: JSON.stringify({ password: badInput })
      }),
      env: SYNTHETIC_ENV
    });
    assert.equal(r.status, 401);
  }
  const blocked = await unlock.onRequestPost({
    request: new Request('https://loon-rules-ctp.pages.dev/api/unlock', {
      method: 'POST',
      headers: { 'CF-Connecting-IP': '198.51.100.42' },
      body: JSON.stringify({ password: badInput })
    }),
    env: SYNTHETIC_ENV
  });
  assert.equal(blocked.status, 429);
  assert.equal(blocked.headers.get('Retry-After'), '300');
});

test('unlock rejects oversized request bodies (413) and oversized passwords (400)', async () => {
  const fn = load('api/unlock.js');
  const hugePayload = JSON.stringify({ pad: 'x'.repeat(2048) });
  const bigRes = await fn.onRequestPost({
    request: new Request('https://loon.rules.o-ous.com/api/unlock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '198.51.100.88' },
      body: hugePayload
    }),
    env: SYNTHETIC_ENV
  });
  assert.equal(bigRes.status, 413);

  const longInput = 'a'.repeat(160);
  const longRes = await fn.onRequestPost({
    request: new Request('https://loon.rules.o-ous.com/api/unlock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '198.51.100.89' },
      body: JSON.stringify({ password: longInput })
    }),
    env: SYNTHETIC_ENV
  });
  assert.equal(longRes.status, 400);
});
