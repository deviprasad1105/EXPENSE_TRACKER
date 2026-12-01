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

    // The Journal report: after `getByRole('tab', { name: 'Journal', exact: true })`
    this.journal = {
      voucherTypeSelect: this.page.getByRole('combobox', { name: 'Voucher type', exact: true }),
    }

    // The General Ledger report: after `getByRole('tab', { name: 'General Ledger', exact: true })`
    this.generalLedger = {
      ledgerSelect: this.page.getByRole('combobox', { name: 'Ledger', exact: true }),
    }

    // The Trading Account report: after `getByRole('tab', { name: 'Trading Account', exact: true })`
    this.tradingAccount = {
      upToInput: this.page.getByLabel('Up to', { exact: true }),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
    }

    // The Profit & Loss report: after `getByRole('tab', { name: 'Profit & Loss', exact: true })`
    this.profitAndLoss = {
      upToInput: this.page.getByLabel('Up to', { exact: true }),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
    }

    // The Balance Sheet report: after `getByRole('tab', { name: 'Balance Sheet', exact: true })`
    this.balanceSheet = {
      asAtInput: this.page.getByLabel('As at', { exact: true }),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
      capitalAccountButton: this.page.getByRole('button', { name: 'Capital Account', exact: true }),
      lessDrawingsButton: this.page.getByRole('button', { name: 'Less: Drawings', exact: true }),
    }

    // The Cash Flow report: after `getByRole('tab', { name: 'Cash Flow', exact: true })`
    this.cashFlow = {
      upToInput: this.page.getByLabel('Up to', { exact: true }),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
    }
    // </locators>
  }
}
