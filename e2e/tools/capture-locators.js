// Captures the elements of every page into its page object (pages/*.js, components/*.js).
//
//   E2E_BASE_URL=http://localhost:4321 E2E_USER=... E2E_PASSWORD=... [E2E_ADMIN_USER=... E2E_ADMIN_PASSWORD=...] npm run capture
//   npm run capture -- Expenses Settings     (only these pages)
//
// For each field, button, link, tab and switch it picks the first locator that finds exactly that element:
// an id or data-tour, then its label, then its role and name, then its placeholder. Texts with numbers in them
// (counts, amounts) become a regular expression on the words before the number. Rows of tables are left out
// (they are data), as are elements that only exist with records.
//
// Only the block between `// <locators>` and `// </locators>` is rewritten, so actions added to a page file stay.
// Capture with an account that has no records of its own: what is captured is written into files that are committed.
import { chromium } from '@playwright/test'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { PAGES } from '../pages/registry.js'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const BASE = (process.env.E2E_BASE_URL || 'http://localhost:4321').replace(/\/$/, '')
const USER = { username: process.env.E2E_USER, password: process.env.E2E_PASSWORD }
const ADMIN = { username: process.env.E2E_ADMIN_USER, password: process.env.E2E_ADMIN_PASSWORD }


// ---------- in the browser: the elements of a part of the page ----------
function collect(scope) {
  // The menu, the top bar (inside <main>), the page's reminder banner and the Add button are the shell's, not each page's
  const SHELL = 'aside, header, nav.bottom-nav, .banner, .fab'
  const roots = scope === 'shell' ? [...document.querySelectorAll(SHELL)]
    : scope === 'quickadd' ? [...document.querySelectorAll('.modal')]
    : [document.querySelector('main') || document.body]
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden' }
  // What a screen reader reads: without the parts hidden from it (e.g. the * of a required field)
  const text = (el) => {
    const c = el.cloneNode(true)
    c.querySelectorAll('[aria-hidden=true]').forEach((x) => x.remove())
    return (c.textContent || '').replace(/\s+/g, ' ').trim()
  }
  const out = []
  const seen = new Set() // a menu inside the sidebar is both a root and inside one: each element once
  let n = 0
  for (const root of roots) {
    for (const el of root.querySelectorAll('input, select, textarea, button, a[href], [role=tab], [role=switch], [role=checkbox], [role=radio], [role=radiogroup], [role=tablist]')) {
      if (seen.has(el)) continue
      seen.add(el)
      if (el.closest('tbody') || el.closest('[aria-hidden=true]') || (el.type === 'hidden')) continue
      // A group's options (e.g. the categories to pick from) depend on the data: the group is captured instead
      if (['radio', 'tab'].includes(el.getAttribute('role')) && el.parentElement.closest('[role=radiogroup], [role=tablist]')) continue
      if (scope === 'page' && el.closest(SHELL)) continue
      if (scope !== 'quickadd' && el.closest('.modal')) continue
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
      const scopeSel = el.closest('.modal') ? '.modal' : el.closest('aside') ? 'aside' : el.closest('nav.bottom-nav') ? 'nav.bottom-nav'
        : el.closest('header') ? 'header' : el.closest('main') ? 'main' : ''
      el.dataset.e2eCap = String(++n)
      out.push({ cap: String(n), tag, type: el.type || '', role, name, label, fieldLabel, id: el.id || '', tour: el.dataset.tour || '', testid: el.dataset.testid || '',
        placeholder: el.placeholder || '', scopeSel })
    }
  }
  return out
}

// ---------- in node: a locator per element ----------
const q = (s) => `'${s.replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`
const dynamic = (s) => /[\d₹]/.test(s)
const stem = (s) => s.split(/[\d₹]/)[0].replace(/[\s(·:,-]+$/, '').trim()
const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')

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
  return c
}

const SCOPE = { main: 'this.main', aside: "this.page.locator('aside')", 'nav.bottom-nav': "this.page.locator('nav.bottom-nav')",
  header: "this.page.locator('header')", '.modal': "this.page.locator('.modal')" }

const SUFFIX = { button: 'Button', link: 'Link', textbox: 'Input', searchbox: 'Search', spinbutton: 'Input', combobox: 'Select', checkbox: 'Checkbox',
  radio: 'Radio', tab: 'Tab', switch: 'Switch', radiogroup: 'Group', tablist: 'Tabs' }
function propName(e, used) {
  const words = (stem(e.name) || e.name || e.id || e.tour || e.role).replace(/[^A-Za-z0-9 ]+/g, ' ').trim().split(/\s+/).filter(Boolean).slice(0, 4)
  let base = words.map((w, i) => (i ? w[0].toUpperCase() + w.slice(1).toLowerCase() : w.toLowerCase())).join('') || 'element'
  if (/^\d/.test(base)) base = 'el' + base
  const suffix = SUFFIX[e.role] || (e.type === 'file' ? 'File' : '')
  if (suffix && !base.toLowerCase().endsWith(suffix.toLowerCase())) base += suffix
  let name = base
  for (let i = 2; used.has(name); i++) name = base + i
  used.add(name)
  return name
}

async function resolve(page, e) {
  const wheres = [['this.page', page], ...(e.scopeSel ? [[SCOPE[e.scopeSel], page.locator(e.scopeSel).first()]] : [])]
  const list = candidates(e)
  // eslint-disable-next-line no-new-func
  const make = (where, code) => new Function('p', `return p.${code}`)(where)
  for (const code of list) {
    for (const [prefix, where] of wheres) {
      try {
        const loc = make(where, code)
        if ((await loc.count()) === 1 && (await loc.getAttribute('data-e2e-cap')) === e.cap) return `${prefix}.${code}`
      } catch { /* not this one */ }
    }
  }
  // Last resort: the nth of several that look the same (marked, so it stands out when the page changes)
  for (const code of list) {
    const [prefix, where] = wheres[wheres.length - 1]
    try {
      const caps = await make(where, code).evaluateAll((els) => els.map((x) => x.dataset.e2eCap))
      const i = caps.indexOf(e.cap)
      if (i >= 0 && caps.length <= 6) return `${prefix}.${code}.nth(${i}) // ${i + 1} of ${caps.length} alike`
    } catch { /* not this one */ }
  }
  return null
}

// ---------- the page file ----------
function render(name, file, path, who, about, scope, lines, skipped) {
  const cls = file.split('/').pop().replace('.js', '')
  const block = [
    '    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes',
    ...(scope === 'page' ? ["    this.main = page.locator('main')"] : []),
    ...lines.map(([prop, code, e]) => `    this.${prop} = ${code}${e.role ? '' : ''}`),
    ...(skipped ? [`    // (${skipped} element(s) had no locator that finds only them: see the capture's output)`] : []),
    '    // </locators>',
  ].join('\n')
  const target = join(ROOT, file)
  if (existsSync(target)) {
    const old = readFileSync(target, 'utf8')
    const re = /[ \t]*\/\/ <locators>[\s\S]*?\/\/ <\/locators>/
    if (re.test(old)) return old.replace(re, block)
  }
  const base = file.startsWith('components/') ? "'../pages/BasePage.js'" : "'./BasePage.js'"
  return `import { BasePage } from ${base}

/** ${about}${path ? ` (${path})` : ''}${who === 'admin' ? '. Administrators only.' : ''} */
export class ${cls} extends BasePage {
  static path = ${q(path)}

  constructor(page) {
    super(page)
${block}
  }
}
`
}

async function signIn(page, who) {
  const cred = who === 'admin' ? ADMIN : USER
  if (!cred.username || !cred.password) throw new Error(`Set E2E_${who === 'admin' ? 'ADMIN_' : ''}USER and E2E_${who === 'admin' ? 'ADMIN_' : ''}PASSWORD`)
  await page.goto(`${BASE}/login`)
  await page.locator('#username').fill(cred.username)
  await page.locator('#password').fill(cred.password)
  await page.locator('#password').press('Enter')
  await page.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 15000 })
}

const only = process.argv.slice(2)
const browser = await chromium.launch({ channel: process.env.E2E_CHANNEL || 'chrome', headless: true })
const sessions = {}
async function pageFor(who) {
  if (!(who in sessions)) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
    const page = await ctx.newPage()
    page.setDefaultTimeout(10000)
    sessions[who] = who ? signIn(page, who).then(() => page) : Promise.resolve(page)  // a failed sign-in fails once, not per page
  }
  return sessions[who]
}

let failed = 0
for (const [name, file, path, who, about, scope = 'page'] of PAGES) {
  if (only.length && !only.includes(name)) continue
  if (who === 'admin' && !ADMIN.username) { console.log(`- ${name}: skipped (no E2E_ADMIN_USER)`); continue }
  try {
    const page = await pageFor(who)
    await page.goto(BASE + path)
    await page.waitForLoadState('networkidle')
    if (scope === 'quickadd') {
      await page.locator('.fab').click()
      await page.locator('.modal').waitFor()
    }
    await page.waitForTimeout(500)
    const elements = await page.evaluate(collect, scope)
    const used = new Set(['page', 'main'])
    const lines = []
    const missing = []
    for (const e of elements) {
      const code = await resolve(page, e)
      if (code) lines.push([propName(e, used), code, e])
      else missing.push(`${e.role || e.tag} "${e.name || e.id || e.placeholder}"`)
    }
    if (scope === 'quickadd') await page.keyboard.press('Escape')
    const target = join(ROOT, file)
    mkdirSync(dirname(target), { recursive: true })
    writeFileSync(target, render(name, file, path, who, about, scope, lines, missing.length))
    console.log(`✓ ${name}: ${lines.length} element(s) → ${file}${missing.length ? `; no unique locator for ${missing.length}: ${missing.slice(0, 6).join(', ')}${missing.length > 6 ? '…' : ''}` : ''}`)
  } catch (err) {
    failed++
    console.log(`✗ ${name}: ${err.message.split('\n')[0]}`)
  }
}
await browser.close()
process.exit(failed ? 1 : 0)
