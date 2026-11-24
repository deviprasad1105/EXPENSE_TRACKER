import { BasePage } from './BasePage.js'

/** Split bills (/splits) */
export class SplitsPage extends BasePage {
  static path = '/splits'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.newGroupButton = this.page.getByRole('button', { name: 'New group', exact: true })
    // </locators>
  }
}
