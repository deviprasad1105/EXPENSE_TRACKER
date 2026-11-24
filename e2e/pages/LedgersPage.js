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

    // A new ledger (pop-up): after `getByRole('button', { name: 'New ledger', exact: true })`
    this.newLedger = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      nameInput: this.page.locator('div:has(> label:text-is("Name")) input'),
      underGroupSelect: this.page.locator('div:has(> label:text-is("Under group")) select'),
      activeCheckbox: this.page.getByLabel('Active', { exact: true }),
      depreciationAddedBackInCheckbox: this.page.getByLabel('Depreciation (added back in the cash flow statement)', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      saveButton: this.page.getByRole('button', { name: 'Save', exact: true }),
    }
    // </locators>
  }
}
