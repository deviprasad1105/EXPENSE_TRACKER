// Loads data/seed.json into the test account through the API, so pages show tables, row buttons and panels.
//   E2E_BASE_URL=… E2E_USER=… E2E_PASSWORD=… npm run seed
// Safe to run again: what is already there (by name) is left alone. Never point it at an account with real data.
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const BASE = (process.env.E2E_BASE_URL || 'http://localhost:4321').replace(/\/$/, '')
const seed = JSON.parse(readFileSync(join(ROOT, 'data/seed.json'), 'utf8'))
const day = (n) => new Date(Date.now() - n * 864e5).toISOString().slice(0, 10)

let token
async function api(method, path, body) {
  const res = await fetch(`${BASE}/api${path}`, {
    method,
    headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  if (!res.ok) throw new Error(`${method} ${path}: ${res.status} ${text.slice(0, 200)}`)
  return text ? JSON.parse(text) : null
}
const log = (what, added) => console.log(`${added ? '+ added' : '= already there'}: ${what}`)
const list = (x) => (Array.isArray(x) ? x : x?.items || x?.groups || [])

const login = await fetch(`${BASE}/api/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: new URLSearchParams({ username: process.env.E2E_USER || '', password: process.env.E2E_PASSWORD || '' }),
})
if (!login.ok) throw new Error(`Sign-in failed (${login.status}): set E2E_USER and E2E_PASSWORD`)
token = (await login.json()).access_token

// Accounts, with the card's settings and statement bill
const accounts = Object.fromEntries((await api('GET', '/accounts')).map((a) => [a.name, a]))
for (const { card, bill, ...a } of seed.accounts) {
  const added = !accounts[a.name]
  if (added) accounts[a.name] = await api('POST', '/accounts', a)
  log(`account ${a.name}`, added)
  if (card) await api('PUT', `/cards/${accounts[a.name].id}/settings`, card)
  if (bill && added) {
    await api('POST', `/cards/${accounts[a.name].id}/bills`, {
      due_date: day(-bill.dueInDays), total_due: bill.total_due, min_due: bill.min_due, statement_date: day(bill.statementDaysAgo),
    })
    log(`bill of ${a.name}`, true)
  }
}
const acc = (name) => accounts[name].id
const range = `start=${day(60)}&end=${day(-60)}`

const haveExp = new Set((await api('GET', `/expenses?${range}`)).map((e) => e.item_name))
for (const e of seed.expenses) {
  if (!haveExp.has(e.item_name)) {
    await api('POST', '/expenses', { expense_date: day(e.daysAgo), item_name: e.item_name, category: e.category, amount: e.amount, account_id: acc(e.account) })
  }
  log(`expense ${e.item_name}`, !haveExp.has(e.item_name))
}
const haveFund = new Set((await api('GET', `/funds?${range}`)).map((f) => f.source))
for (const f of seed.funds) {
  if (!haveFund.has(f.source)) {
    await api('POST', '/funds', { fund_date: day(f.daysAgo), source: f.source, category: f.category, amount: f.amount, account_id: acc(f.account) })
  }
  log(`money received ${f.source}`, !haveFund.has(f.source))
}
const haveTr = new Set((await api('GET', '/accounts/transfers?offset=0&limit=200')).map((t) => t.note))
for (const t of seed.transfers) {
  if (!haveTr.has(t.note)) {
    await api('POST', '/accounts/transfers', { from_account_id: acc(t.from), to_account_id: acc(t.to), amount: t.amount, transfer_date: day(t.daysAgo), note: t.note })
  }
  log(`transfer ${t.note}`, !haveTr.has(t.note))
}
const haveHold = new Set((await api('GET', '/investments')).holdings.map((h) => h.name))
for (const { valuedDaysAgo, ...h } of seed.holdings) {
  if (!haveHold.has(h.name)) await api('POST', '/investments', { ...h, valued_on: day(valuedDaysAgo) })
  log(`holding ${h.name}`, !haveHold.has(h.name))
}
const names = async (path, key = 'name') => new Set(list(await api('GET', path)).map((x) => x[key]))
const haveItems = await names('/daily-items')
for (const i of seed.dailyItems) {
  if (!haveItems.has(i.name)) await api('POST', '/daily-items', i)
  log(`daily item ${i.name}`, !haveItems.has(i.name))
}
const haveBudgets = list(await api('GET', '/budgets'))
for (const b of seed.budgets) {
  const has = haveBudgets.some((x) => x.scope === b.scope && (x.target || null) === (b.target || null))
  if (!has) await api('POST', '/budgets', b)
  log(`budget ${b.scope}`, !has)
}
const haveSubs = await names('/subscriptions')
for (const { startDaysAgo, ...s } of seed.subscriptions) {
  if (!haveSubs.has(s.name)) await api('POST', '/subscriptions', { ...s, start_date: day(startDaysAgo) })
  log(`subscription ${s.name}`, !haveSubs.has(s.name))
}
const haveBills = await names('/bills')
for (const { dueInDays, ...b } of seed.bills) {
  if (!haveBills.has(b.name)) await api('POST', '/bills', { ...b, due_date: day(-dueInDays) })
  log(`bill ${b.name}`, !haveBills.has(b.name))
}
const haveAliases = await names('/aliases', 'alias')
for (const a of seed.aliases) {
  if (!haveAliases.has(a.alias)) await api('POST', '/aliases', a)
  log(`alias ${a.alias}`, !haveAliases.has(a.alias))
}
const haveGroups = await names('/splits/groups')
for (const g of seed.splitGroups) {
  if (!haveGroups.has(g.name)) await api('POST', '/splits/groups', g)
  log(`split group ${g.name}`, !haveGroups.has(g.name))
}
console.log('Done.')
