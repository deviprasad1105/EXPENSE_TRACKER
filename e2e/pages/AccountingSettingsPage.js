import { BasePage } from './BasePage.js'

/** Accounting: settings (/accounting/settings) */
export class AccountingSettingsPage extends BasePage {
  static path = '/accounting/settings'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.businessAndLockButton = this.page.getByRole('button', { name: 'Business & lock', exact: true })
    this.postingRulesButton = this.page.getByRole('button', { name: 'Posting rules', exact: true })
    this.stockButton = this.page.getByRole('button', { name: 'Stock', exact: true })
    this.reSyncButton = this.page.getByRole('button', { name: 'Re-sync', exact: true })
    this.businessNameInput = this.page.locator('div:has(> label:text-is("Business name")) input')
    this.stateSelect = this.page.locator('div:has(> label:text-is("State")) select')
    this.gstinInput = this.page.locator('div:has(> label:text-is("GSTIN")) input')
    this.saveButton = this.page.getByRole('button', { name: 'Save', exact: true })
    this.lockUpToInput = this.page.locator('div:has(> label:text-is("Lock up to")) input')
    this.openCalendarButton = this.page.getByRole('button', { name: 'Open calendar', exact: true })
    this.lockButton = this.page.getByRole('button', { name: 'Lock', exact: true })

    // The Posting rules tab: after `getByRole('button', { name: 'Posting rules', exact: true })`
    this.postingRules = {
      ledgerForFoodSelect: this.page.getByRole('combobox', { name: 'Ledger for Food', exact: true }),
      ledgerForGroceriesSelect: this.page.getByRole('combobox', { name: 'Ledger for Groceries', exact: true }),
      ledgerForTransportSelect: this.page.getByRole('combobox', { name: 'Ledger for Transport', exact: true }),
      ledgerForRefundsSelect: this.page.getByRole('combobox', { name: 'Ledger for Refunds', exact: true }),
      ledgerForSalarySelect: this.page.getByRole('combobox', { name: 'Ledger for Salary', exact: true }),
    }

    // The Stock tab: after `getByRole('button', { name: 'Stock', exact: true })`
    this.stock = {
      spinbuttonInput: this.page.locator('tbody td:nth-child(2) input[type=number]'),
      notEnteredInput: this.page.getByRole('spinbutton', { name: 'Not entered', exact: true }),
    }
    // </locators>
  }
}
