// node --import ./tests/resolve-ts.mjs --test "tests/*.test.ts"   (Node 22.18+ : types TypeScript retirés à la volée)
import { test, beforeEach } from 'node:test'
import assert from 'node:assert/strict'

const store = new Map<string, string>()
Object.assign(globalThis, {
  localStorage: {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => { store.set(k, v) },
    removeItem: (k: string) => { store.delete(k) },
  },
  window: { location: { href: '/' } },
})
const reply = (status: number, body: unknown = {}) => async () => new Response(JSON.stringify(body), { status })

const { api } = await import('../src/lib/api.ts')
const { isAuthenticated } = await import('../src/lib/auth.ts')

beforeEach(() => {
  store.clear()
  store.set('user', JSON.stringify({ id: 1, username: 'boss', role: 'superadmin' }))
  ;(globalThis as any).window.location.href = '/'
})

test('api.logout oublie l\'utilisateur local', async () => {
  globalThis.fetch = reply(200, { ok: true }) as typeof fetch
  await api.logout()
  assert.equal(isAuthenticated(), false)
})

test('api.logout oublie l\'utilisateur même si le serveur ne répond pas', async () => {
  globalThis.fetch = (async () => { throw new TypeError('réseau') }) as typeof fetch
  await api.logout().catch(() => {})
  assert.equal(isAuthenticated(), false)
})

test('session tombée côté serveur : la page publique oublie l\'utilisateur sans rediriger', async () => {
  globalThis.fetch = reply(401, { error: 'Unauthorized' }) as typeof fetch
  assert.equal(await api.session(), null)
  assert.equal(isAuthenticated(), false)
  assert.equal((globalThis as any).window.location.href, '/')
})

test('session vivante : l\'utilisateur reste', async () => {
  globalThis.fetch = reply(200, { user: { id: 1, username: 'boss', role: 'superadmin' } }) as typeof fetch
  assert.equal((await api.session())?.username, 'boss')
  assert.equal(isAuthenticated(), true)
})

test('serveur injoignable : on ne déconnecte pas sur une simple panne réseau', async () => {
  globalThis.fetch = (async () => { throw new TypeError('réseau') }) as typeof fetch
  await api.session().catch(() => {})
  assert.equal(isAuthenticated(), true)
})
