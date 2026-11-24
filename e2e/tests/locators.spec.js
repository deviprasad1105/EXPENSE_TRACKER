// Every locator in every page object finds exactly one element on its page: run after `npm run capture`, and in
// CI, so a page change that breaks a locator fails here first, by name.
import { PAGES } from '../pages/registry.js'
import { expect, test } from './fixtures.js'

for (const [name, file, , who, , scope = 'page'] of PAGES) {
  test(`${name}: every locator finds its element`, async ({ as }) => {
    test.skip(who === 'admin' && !process.env.E2E_ADMIN_USER, 'No E2E_ADMIN_USER')
    const PageClass = Object.values(await import(`../${file}`))[0]
    const po = new PageClass(await as(who))
    await po.open()
    if (scope === 'quickadd') await po.page.locator('.fab').click()
    const props = Object.entries(po).filter(([k, v]) => k !== 'main' && v && typeof v.count === 'function' && typeof v.click === 'function')
    expect(props.length, `${file} has locators`).toBeGreaterThan(0)
    for (const [prop, loc] of props) await expect.soft(loc, `${name}.${prop}`).toHaveCount(1)
  })
}
