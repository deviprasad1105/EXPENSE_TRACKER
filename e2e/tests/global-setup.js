// Signs in once per account before the tests and saves the session to .auth/ (git-ignored), so tests start signed in
// instead of signing in again each time (the app limits repeated sign-ins).
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { signIn } from './fixtures.js'

export default async function globalSetup(config) {
  const { baseURL, channel } = config.projects[0].use
  mkdirSync('.auth', { recursive: true })
  const browser = await chromium.launch({ channel })
  for (const who of ['user', 'admin']) {
    if (!process.env[who === 'admin' ? 'E2E_ADMIN_USER' : 'E2E_USER']) continue
    const context = await browser.newContext({ baseURL })
    const page = await context.newPage()
    await signIn(page, who)
    await context.storageState({ path: `.auth/${who}.json` })
    await context.close()
  }
  await browser.close()
}
