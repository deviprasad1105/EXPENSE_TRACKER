import { BasePage } from './BasePage.js'

/** Accounting: bank reconciliation (/accounting/bank) */
export class BankReconciliationPage extends BasePage {
  static path = '/accounting/bank'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.bankLedgerSelect = this.page.getByRole('combobox', { name: 'Bank ledger', exact: true })
    this.chooseFile = this.page.locator('input[type=file]')
    this.autoMatchButton = this.page.getByRole('button', { name: 'Auto-match', exact: true })
    this.asAtInput = this.page.getByLabel('As at', { exact: true })
    this.openCalendarButton = this.page.getByRole('button', { name: 'Open calendar', exact: true })
    this.excelButton = this.page.getByRole('button', { name: 'Excel', exact: true })
    this.pdfButton = this.page.getByRole('button', { name: 'PDF', exact: true })
    // </locators>
  }
}
