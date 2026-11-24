// Captures the elements of every page into its page object (pages/*.js, components/*.js).
//
//   E2E_BASE_URL=http://localhost:4321 E2E_USER=… E2E_PASSWORD=… [E2E_ADMIN_USER=… E2E_ADMIN_PASSWORD=…] npm run capture
//   npm run capture -- Expenses Settings     (only these pages)
//
// What is captured, per page (see pages/registry.js):
//   - the page as it opens: each field, button, link, tab bar and switch, with the first locator that finds exactly
//     that element: an id or data-tour, its label, its role and name, its placeholder, a label next to it, then the
//     part of the page it is in; last, `.nth(i)` among look-alikes (marked `// i of n alike`)
//   - each table: `xRow(text)` (the row containing the text) and one function per thing in a row, e.g.
//     `historyRowDeleteButton(text)`; names that carry the row's own text ("Edit Test lunch") match on their start
//   - each state (a tab, a panel, a pop-up reached by clicks): its new elements, in a group, e.g. `this.pay.amountInput`
// Texts with numbers (counts, amounts) match on the words before the number. Elements named after a record of the
// seed data ("Test …") are left out outside tables: they would only exist with that data.
//
// Only the block between `// <locators>` and `// </locators>` is rewritten, so actions added to a page file stay.
// Capture with the test account and its made-up data (`npm run seed`): what is captured is committed.
import { chromium } from '@playwright/test'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { PAGES } from '../pages/registry.js'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const BASE = (process.env.E2E_BASE_URL || 'http://localhost:4321').replace(/\/$/, '')
const USER = { username: process.env.E2E_USER, password: process.env.E2E_PASSWORD }
const ADMIN = { username: process.env.E2E_ADMIN_USER, password: process.env.E2E_ADMIN_PASSWORD }
const SEED = /\bTest [A-Z]?[a-z]/ // names of the seed data's records

// ---------- in the browser ----------
function collect({ scope, within, rows, seed }) {
  // The menu, the top bar (inside <main>), the page's reminder banner and the Add button are the shell's, not each page's
  const SHELL = 'aside, header, nav.bottom-nav, .banner, .fab'
  const modals = [...document.querySelectorAll('.modal')]
  const roots = within === '.modal' || scope === 'modal' ? modals.slice(-1)
    : within === 'header' ? [...document.querySelectorAll('header')]
    : scope === 'shell' ? [...document.querySelectorAll(SHELL)]
    : [document.querySelector('main') || document.body]
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden' }
  // What a screen reader reads: without the parts hidden from it (e.g. the * of a required field)
  const text = (el) => {
    const c = el.cloneNode(true)
    c.querySelectorAll('[aria-hidden=true]').forEach((x) => x.remove())
    return (c.textContent || '').replace(/\s+/g, ' ').trim()
  }
  const seedRe = new RegExp(seed)
  const inModalRoot = roots.some((r) => r.classList.contains('modal'))
  const out = []
  const seen = new Set() // a menu inside the sidebar is both a root and inside one: each element once
  let n = 0
  for (const root of roots) {
    for (const el of root.querySelectorAll('input, select, textarea, button, a[href], [role=tab], [role=switch], [role=checkbox], [role=radio], [role=radiogroup], [role=tablist]')) {
      if (seen.has(el)) continue
      seen.add(el)
      if ((!rows && el.closest('tbody')) || el.closest('[aria-hidden=true]') || el.type === 'hidden') continue
      // A group's options (e.g. the categories to pick from) depend on the data: the group is captured instead
      if (['radio', 'tab'].includes(el.getAttribute('role')) && el.parentElement.closest('[role=radiogroup], [role=tablist]')) continue
      if (scope === 'page' && within !== 'header' && el.closest(SHELL)) continue
      if (!inModalRoot && el.closest('.modal')) continue
      if (!visible(el) && !(el.tagName === 'INPUT' && ['checkbox', 'radio', 'file'].includes(el.type))) continue
      const tag = el.tagName.toLowerCase()
      const label = el.labels?.[0] ? text(el.labels[0]) : (el.getAttribute('aria-labelledby') ? text(document.getElementById(el.getAttribute('aria-labelledby')) || el) : '')
      const role = el.getAttribute('role') || (tag === 'a' ? 'link' : tag === 'button' ? 'button' : tag === 'select' ? 'combobox' : tag === 'textarea' ? 'textbox'
        : tag === 'input' ? ({ checkbox: 'checkbox', radio: 'radio', number: 'spinbutton', search: 'searchbox', submit: 'button', button: 'button', file: '' }[el.type] ?? 'textbox') : '')
      // A label next to the field but not tied to it (<div><label>Type</label><select>…): the field's container
      let fieldLabel = ''
      if (!label && ['input', 'select', 'textarea'].includes(tag)) {
        for (let box = el.parentElement, i = 0; box && i < 3 && !fieldLabel; box = box.parentElement, i++) {
          const l = [...box.children].find((c) => c.tagName === 'LABEL' && !c.contains(el))
          if (l) fieldLabel = text(l)
        }
      }
      const name = (el.getAttribute('aria-label') || label || (['button', 'link', 'tab', 'radio', 'checkbox', 'switch'].includes(role) ? text(el) : '') || fieldLabel || el.title || el.placeholder || '').trim()
      if (seedRe.test(name)) continue // a record's own button (e.g. "Edit Test lunch"): the table's row functions cover it
      const scopeSel = el.closest('.modal') ? '.modal' : el.closest('aside') ? 'aside' : el.closest('nav.bottom-nav') ? 'nav.bottom-nav'
        : el.closest('header') ? 'header' : el.closest('main') ? 'main' : ''
      // In a table row: its column, for fields without a name (a row being edited in place)
      const td = el.closest('td')
      const col = td ? [...td.parentElement.children].indexOf(td) + 1 : 0
      el.dataset.e2eCap = String(++n)
      out.push({ cap: String(n), tag, type: el.type || '', role, name, label, fieldLabel, id: el.id || '', tour: el.dataset.tour || '', testid: el.dataset.testid || '',
        placeholder: el.placeholder || '', scopeSel, col })
    }
  }
  return out
}

// Each table in <main> with rows: its heading, and what is in its first row
function collectTables() {
  const text = (el) => (el?.textContent || '').replace(/\s+/g, ' ').trim()
  const tables = [...document.querySelectorAll('main table')].filter((t) => !t.closest('.modal'))
  return tables.map((t, i) => {
    t.dataset.e2eTable = String(i)
    const card = t.closest('.card')
    const heading = card?.querySelector('h2, h3') && card.querySelectorAll('table').length === 1 ? text(card.querySelector('h2, h3')) : ''
    const row = t.querySelector('tbody tr')
    if (!row) return { i, heading, controls: [] }
    const cells = [...row.children].map(text).filter((c) => c.length > 2)
    const controls = [...row.querySelectorAll('button, a[href], select, input, textarea')].filter((c) => c.type !== 'hidden').map((c) => {
      const tag = c.tagName.toLowerCase()
      const role = tag === 'a' ? 'link' : tag === 'button' ? 'button' : tag === 'select' ? 'combobox' : tag === 'textarea' ? 'textbox'
        : ({ checkbox: 'checkbox', radio: 'radio', number: 'spinbutton' }[c.type] ?? 'textbox')
      const name = (c.getAttribute('aria-label') || (['a', 'button'].includes(tag) ? text(c) : '') || c.title || c.placeholder || '').trim()
      const col = [...row.children].findIndex((td) => td.contains(c))
      const header = text(t.querySelectorAll('thead th')[col])
      return { tag, type: c.type || '', role, name, col, header }
    })
    return { i, heading, cells, controls }
  })
}

// ---------- in node: locators ----------
const q = (s) => `'${s.replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`
const dynamic = (s) => /[\d₹]/.test(s)
const stem = (s) => s.split(/[\d₹]/)[0].replace(/[\s(·:,-]+$/, '').trim()
const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')
const camel = (s) => {
  const words = s.replace(/&/g, ' and ').replace(/[^A-Za-z0-9 ]+/g, ' ').trim().split(/\s+/).filter(Boolean).slice(0, 4)
  const out = words.map((w, i) => (i ? w[0].toUpperCase() + w.slice(1).toLowerCase() : w.toLowerCase())).join('')
  return /^\d/.test(out) ? `n${out}` : out
}
const Cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s)

function candidates(e) {
  const c = []
  if (e.testid) c.push(`locator('[data-testid="${e.testid}"]')`)
  if (e.id && !/^(:|mui|«)/i.test(e.id) && !/^\d/.test(e.id)) c.push(`locator('#${e.id}')`)
  if (e.tour) c.push(`locator('[data-tour="${e.tour}"]')`)
  if (e.type === 'file') c.push(`locator('input[type=file]')`)
  if (e.label && !dynamic(e.label)) c.push(`getByLabel(${q(e.label)}, { exact: true })`)
  if (e.role && e.name) {
    c.push(`getByRole('${e.role}', { name: ${q(e.name)}, exact: true })`)
    if (dynamic(e.name) && stem(e.name).length >= 3) c.push(`getByRole('${e.role}', { name: /^${reEsc(stem(e.name))}/ })`)
  }
  if (e.fieldLabel && !dynamic(e.fieldLabel)) {
    const what = e.tag === 'input' ? (e.type && e.type !== 'text' ? `input[type=${e.type}]` : 'input') : e.tag
    c.push(`locator('div:has(> label:text-is(${JSON.stringify(e.fieldLabel).replace(/'/g, "\\'")})) ${what}')`)
  }
  if (e.placeholder && !dynamic(e.placeholder)) c.push(`getByPlaceholder(${q(e.placeholder)}, { exact: true })`)
  if (e.col) {
    const what = e.tag === 'input' && e.type && e.type !== 'text' ? `input[type=${e.type}]` : e.tag
    c.push(`locator('tbody td:nth-child(${e.col}) ${what}')`)
  }
  return c
}

const SCOPE = { main: 'this.main', aside: "this.page.locator('aside')", 'nav.bottom-nav': "this.page.locator('nav.bottom-nav')",
  header: "this.page.locator('header')", '.modal': "this.page.locator('.modal')" }
const SUFFIX = { button: 'Button', link: 'Link', textbox: 'Input', searchbox: 'Search', spinbutton: 'Input', combobox: 'Select', checkbox: 'Checkbox',
  radio: 'Radio', tab: 'Tab', switch: 'Switch', radiogroup: 'Group', tablist: 'Tabs' }
function propName(e, used, prefix = '') {
  let base = camel(stem(e.name) || e.name || e.id || e.tour || e.role) || 'element'
  const suffix = SUFFIX[e.role] || (e.type === 'file' ? 'File' : '')
  if (suffix && !base.toLowerCase().endsWith(suffix.toLowerCase())) base += suffix
  if (prefix) base = prefix + Cap(base)
  let name = base
  for (let i = 2; used.has(name); i++) name = base + i
  used.add(name)
  return name
}

// eslint-disable-next-line no-new-func
const run = (where, code) => new Function('p', `return p.${code}`)(where)

async function resolve(page, e) {
  const scoped = e.scopeSel === '.modal' ? page.locator('.modal').last() : e.scopeSel ? page.locator(e.scopeSel).first() : null
  const wheres = [['this.page', page], ...(scoped ? [[SCOPE[e.scopeSel], scoped]] : [])]
  const list = candidates(e)
  for (const code of list) {
    for (const [prefix, where] of wheres) {
      try {
        const loc = run(where, code)
        if ((await loc.count()) === 1 && (await loc.getAttribute('data-e2e-cap')) === e.cap) return `${prefix}.${code}`
      } catch { /* not this one */ }
    }
  }
  // Last resort: the nth of several that look the same (marked, so it stands out when the page changes)
  for (const code of list) {
    const [prefix, where] = wheres[wheres.length - 1]
    try {
      const caps = await run(where, code).evaluateAll((els) => els.map((x) => x.dataset.e2eCap))
      const i = caps.indexOf(e.cap)
      if (i >= 0 && caps.length <= 6) return `${prefix}.${code}.nth(${i}) // ${i + 1} of ${caps.length} alike`
    } catch { /* not this one */ }
  }
  return null
}

async function elementsOf(page, opts, used, prefix = '', skip = new Set()) {
  const lines = []
  const missing = []
  for (const e of await page.evaluate(collect, { ...opts, seed: SEED.source })) {
    const code = await resolve(page, e)
    if (!code) { missing.push(`${e.role || e.tag} "${e.name || e.id || e.placeholder}"`); continue }
    if (skip.has(code)) continue
    lines.push([propName(e, used, prefix), code])
  }
  return { lines, missing }
}

// Tables: the table, its row by text, and what is in a row
async function tablesOf(page, used, pageName) {
  const lines = []
  const tables = (await page.evaluate(collectTables)).filter((t) => t.controls.length)
  for (const t of tables) {
    const key = propName({ name: (!dynamic(t.heading) && t.heading) || pageName, role: '' }, used)
    let code = null
    if (t.heading && !dynamic(t.heading)) {
      const c = `this.main.locator('.card', { has: this.page.getByRole('heading', { name: ${q(t.heading)}, exact: true }) }).locator('table')`
      const loc = page.locator('main .card', { has: page.getByRole('heading', { name: t.heading, exact: true }) }).locator('table')
      if ((await loc.count()) === 1 && (await loc.getAttribute('data-e2e-table')) === String(t.i)) code = c
    }
    if (!code) {
      const all = await page.locator('main table').evaluateAll((els) => els.filter((x) => !x.closest('.modal')).map((x) => x.dataset.e2eTable))
      code = all.length === 1 ? "this.main.locator('table')" : `this.main.locator('table').nth(${all.indexOf(String(t.i))}) // ${all.indexOf(String(t.i)) + 1} of ${all.length} tables`
    }
    const table = `${key}Table`
    used.add(table)
    lines.push([table, code.replace(/ \/\/ .*$/, ''), code.includes('//') ? code.replace(/^.* \/\/ /, '') : ''])
    const row = `${key}Row`
    used.add(row)
    lines.push([row, `(text) => this.${table}.locator('tbody tr', { hasText: text })`, 'the row that contains `text`'])
    const per = {}
    for (const c of t.controls) {
      // A name carrying the row's own text ("Edit Test lunch", "Category of Test refund"): match on its start
      let nm = c.name
      const own = (t.cells || []).find((cell) => cell && nm.includes(cell) && nm !== cell) || (SEED.test(nm) ? nm.slice(nm.search(SEED)) : '')
      if (own) nm = nm.replace(own, '').trim()
      let what
      if (nm && !dynamic(nm)) what = own ? `getByRole('${c.role}', { name: /^${reEsc(nm)}/ })` : `getByRole('${c.role}', { name: ${q(nm)}, exact: true })`
      else if (nm && stem(nm).length >= 3) what = `getByRole('${c.role}', { name: /^${reEsc(stem(nm))}/ })`
      else {
        const k = `${c.col}:${c.tag}`
        per[k] = (per[k] || 0) + 1
        what = `locator('td').nth(${c.col}).locator('${c.tag === 'input' && c.type ? `input[type=${c.type}]` : c.tag}')${per[k] > 1 ? `.nth(${per[k] - 1})` : ''}`
      }
      const prop = propName({ name: nm || c.header || c.tag, role: c.role }, used, row)
      lines.push([prop, `(text) => this.${row}(text).${what}`, ''])
    }
  }
  return lines
}

// ---------- the page file ----------
function render(p, base, tables, groups, skipped) {
  const cls = p.file.split('/').pop().replace('.js', '')
  const line = ([prop, code, note], ind) => `${ind}this.${prop} = ${code}${note ? ` // ${note}` : ''}`
  const block = [
    '    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes',
    ...((p.scope || 'page') === 'page' ? ["    this.main = page.locator('main')"] : []),
    ...base.map((l) => line(l, '    ')),
    ...(tables.length ? ['', '    // Tables: a row by any text in it, and what is in a row (e.g. a row\'s Edit button)'] : []),
    ...tables.map((l) => line(l, '    ')),
    ...groups.filter((g) => g.lines.length).flatMap(({ state, lines }) => [
      '',
      `    // ${state.about}: after ${state.steps.map((s) => `\`${s}\``).join(', then ')}`,
      `    this.${state.name} = {`,
      ...lines.map(([prop, code]) => {
        const [c, note] = code.split(' // ')
        return `      ${prop}: ${c},${note ? ` // ${note}` : ''}`
      }),
      '    }',
    ]),
    ...(skipped.length ? ['', `    // No locator found for: ${skipped.join(', ')}`] : []),
    '    // </locators>',
  ].join('\n')
  const target = join(ROOT, p.file)
  if (existsSync(target)) {
    const old = readFileSync(target, 'utf8')
    const re = /[ \t]*\/\/ <locators>[\s\S]*?\/\/ <\/locators>/
    if (re.test(old)) return old.replace(re, block)
  }
  const baseImport = p.file.startsWith('components/') ? "'../pages/BasePage.js'" : "'./BasePage.js'"
  const open = p.open ? `
  /** Opens ${p.path}, then ${p.open.length === 1 ? 'clicks' : 'click'} through to this page. */
  async open() {
    await super.open()
${p.open.map((s) => `    await this.page.${s}.click()`).join('\n')}
    await this.page.waitForLoadState('networkidle')
    return this
  }
` : ''
  return `import { BasePage } from ${baseImport}

/** ${p.about}${p.path ? ` (${p.path})` : ''}${p.who === 'admin' ? '. Administrators only.' : ''} */
export class ${cls} extends BasePage {
  static path = ${q(p.path)}

  constructor(page) {
    super(page)
${block}
  }
${open}}
`
}

// ---------- run ----------
async function signIn(page, who) {
  const cred = who === 'admin' ? ADMIN : USER
  if (!cred.username || !cred.password) throw new Error(`Set E2E_${who === 'admin' ? 'ADMIN_' : ''}USER and E2E_${who === 'admin' ? 'ADMIN_' : ''}PASSWORD`)
  await page.goto(`${BASE}/login`)
  await page.locator('#username').fill(cred.username)
  await page.locator('#password').fill(cred.password)
  await page.locator('#password').press('Enter')
  await page.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 15000 })
}

const browser = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? 'chrome', headless: true })
const sessions = {}
function pageFor(who) {
  if (!(who in sessions)) {
    sessions[who] = (async () => {
      const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
      const page = await ctx.newPage()
      page.setDefaultTimeout(8000)
      page.on('dialog', (d) => d.dismiss()) // never confirm anything while capturing
      if (who) await signIn(page, who)
      return page
    })()
  }
  return sessions[who] // a failed sign-in fails once, not per page
}

async function reach(page, p, steps = []) {
  await page.goto(BASE + p.path)
  await page.waitForLoadState('networkidle')
  for (const s of [...(p.open || []), ...steps]) {
    await run(page, s).click()
    await page.waitForLoadState('networkidle')
    await page.waitForTimeout(400)
  }
  await page.waitForTimeout(300)
}

const only = process.argv.slice(2)
let failed = 0
for (const p of PAGES) {
  if (only.length && !only.includes(p.name)) continue
  if (p.who === 'admin' && !ADMIN.username) { console.log(`- ${p.name}: skipped (no E2E_ADMIN_USER)`); continue }
  const scope = p.scope || 'page'
  try {
    const page = await pageFor(p.who)
    await reach(page, p)
    const used = new Set(['page', 'main', 'open', ...(p.states || []).map((s) => s.name)])
    const base = await elementsOf(page, { scope }, used)
    const tables = scope === 'page' ? await tablesOf(page, used, p.name.replace(/([a-z])([A-Z])/g, '$1 $2')) : []
    const baseCodes = new Set(base.lines.map(([, c]) => c))
    const groups = []
    const missing = [...base.missing]
    for (const state of p.states || []) {
      try {
        await reach(page, p, state.steps)
        const got = await elementsOf(page, { scope, within: state.within, rows: state.rows }, new Set(), '', baseCodes)
        groups.push({ state, lines: got.lines })
        missing.push(...got.missing.map((m) => `${state.name}: ${m}`))
      } catch (err) {
        missing.push(`${state.name}: could not open (${err.message.split('\n')[0].slice(0, 80)})`)
      }
    }
    const target = join(ROOT, p.file)
    mkdirSync(dirname(target), { recursive: true })
    writeFileSync(target, render(p, base.lines, tables, groups, missing))
    const n = base.lines.length + tables.length + groups.reduce((t, g) => t + g.lines.length, 0)
    console.log(`✓ ${p.name}: ${n} locator(s)${groups.length ? ` (${groups.map((g) => `${g.state.name} ${g.lines.length}`).join(', ')})` : ''}${missing.length ? `; missing ${missing.length}: ${missing.slice(0, 4).join(' | ')}${missing.length > 4 ? ' …' : ''}` : ''}`)
  } catch (err) {
    failed++
    console.log(`✗ ${p.name}: ${err.message.split('\n')[0]}`)
  }
}
await browser.close()
process.exit(failed ? 1 : 0)
