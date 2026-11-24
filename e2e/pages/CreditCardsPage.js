import { BasePage } from './BasePage.js'

/** Credit cards (/cards) */
export class CreditCardsPage extends BasePage {
  static path = '/cards'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.settingsBankAccountsLink = this.page.getByRole('link', { name: 'Settings → Bank accounts', exact: true })
    // </locators>
  }
}
