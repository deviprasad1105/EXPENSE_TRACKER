// Every locator in every page object finds its element: run after `npm run capture`, and in CI, so a page change
// that breaks a locator fails here first, by name.
//   - a locator finds exactly one element
//   - a table's row functions (`xRow(text)`, `xRowEditButton(text)`…) find something in the seed data's rows
//   - a state's group (e.g. `pay`, `editHolding`) is checked after the clicks that open it (pages/registry.js)
// Needs the seed data in the test account: `npm run seed`.
import { PAGES } from '../pages/registry.js'
import { expect, test } from './fixtures.js'

const isLocator = (v) => v && typeof v.count === 'function' && typeof v.click === 'function'
// eslint-disable-next-line no-new-func
const click = (page, code) => new Function('p', `return p.${code}`)(page).click()

async function check(name, obj) {
  const entries = Object.entries(obj).filter(([k]) => k !== 'main' && k !== 'page')
  let n = 0
  for (const [prop, v] of entries) {
    if (isLocator(v)) {
      await expect.soft(v, `${name}.${prop}`).toHaveCount(1)
      n++
    } else if (typeof v === 'function') {
      // A row function: with '' it means every row; there are seed rows, so it finds at least one
      const count = await v('').count()
      expect.soft(count, `${name}.${prop}('') finds something in the rows`).toBeGreaterThan(0)
      n++
    }
  }
  return n
}

for (const p of PAGES) {
  test.describe(p.name, () => {
    test.skip(p.who === 'admin' && !process.env.E2E_ADMIN_USER, 'No E2E_ADMIN_USER')

    test('the page as it opens', async ({ as }) => {
      const PageClass = Object.values(await import(`../${p.file}`))[0]
      const po = new PageClass(await as(p.who))
      await po.open()
      const plain = Object.fromEntries(Object.entries(po).filter(([k, v]) => isLocator(v) || typeof v === 'function'))
      expect(await check(p.name, plain), `${p.file} has locators`).toBeGreaterThan(0)
    })

    for (const state of p.states || []) {
      test(`${state.name}: ${state.about}`, async ({ as }) => {
        const PageClass = Object.values(await import(`../${p.file}`))[0]
        const po = new PageClass(await as(p.who))
        test.skip(!po[state.name], `${state.name} has nothing of its own`)
        await po.open()
        for (const s of state.steps) {
          await click(po.page, s)
          await po.page.waitForLoadState('networkidle')
        }
        await check(`${p.name}.${state.name}`, po[state.name])
      })
    }
  })
}
