import { BasePage } from './BasePage.js'

/** Accounting: ledgers (/accounting/ledgers) */
export class LedgersPage extends BasePage {
  static path = '/accounting/ledgers'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.findALedgerInput = this.page.getByRole('textbox', { name: 'Find a ledger', exact: true })
    this.newLedgerButton = this.page.getByRole('button', { name: 'New ledger', exact: true })
    // </locators>
  }
}
