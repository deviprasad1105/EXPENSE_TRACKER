import { test as base, expect } from '@playwright/test'
import { existsSync } from 'node:fs'

/** Signs in through the login page as the user (or administrator) from the environment. */
export async function signIn(page, who = 'user') {
  const pre = who === 'admin' ? 'E2E_ADMIN_' : 'E2E_'
  const username = process.env[`${pre}USER`]
  const password = process.env[`${pre}PASSWORD`]
  if (!username || !password) throw new Error(`Set ${pre}USER and ${pre}PASSWORD`)
  await page.goto('/login')
  await page.locator('#username').fill(username)
  await page.locator('#password').fill(password)
  await page.locator('#password').press('Enter')
  await page.waitForURL((u) => !u.pathname.startsWith('/login'))
}

/** The saved session of `who` ('user' / 'admin', from global-setup.js), or none (signed out). */
export const session = (who) => (who && existsSync(`.auth/${who}.json`) ? `.auth/${who}.json` : undefined)

/**
 * `as(who)`: a page signed in as the user or the administrator, or signed out (null). Each test gets its own context.
 *   test('…', async ({ as }) => { const page = await as('user') … })
 */
export const test = base.extend({
  as: async ({ browser }, use) => {
    const contexts = []
    await use(async (who) => {
      if (who && !session(who)) throw new Error(`No session for ${who}: set ${who === 'admin' ? 'E2E_ADMIN_USER' : 'E2E_USER'} and its password`)
      const context = await browser.newContext({ storageState: session(who) })
      contexts.push(context)
      return context.newPage()
    })
    for (const c of contexts) await c.close()
  },
})
export { expect }
