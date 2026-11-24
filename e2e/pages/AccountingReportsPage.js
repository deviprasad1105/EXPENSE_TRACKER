import { BasePage } from './BasePage.js'

/** Accounting: reports (/accounting/reports) */
export class AccountingReportsPage extends BasePage {
  static path = '/accounting/reports'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.reportTabs = this.page.getByRole('tablist', { name: 'Report', exact: true })
    this.financialYearSelect = this.page.getByRole('combobox', { name: 'Financial year', exact: true })
    this.fromInput = this.page.getByLabel('From', { exact: true })
    this.openCalendarButton = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0) // 1 of 2 alike
    this.toInput = this.page.getByLabel('to', { exact: true })
    this.openCalendarButton2 = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1) // 2 of 2 alike
    this.groupedButton = this.page.getByRole('button', { name: 'Grouped', exact: true })
    this.ledgerWiseButton = this.page.getByRole('button', { name: 'Ledger-wise', exact: true })
    this.excelButton = this.page.getByRole('button', { name: 'Excel', exact: true })
    this.pdfButton = this.page.getByRole('button', { name: 'PDF', exact: true })
    // </locators>
  }
}
