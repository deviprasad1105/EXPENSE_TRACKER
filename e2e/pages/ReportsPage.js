import { BasePage } from './BasePage.js'

/** Reports (/reports) */
export class ReportsPage extends BasePage {
  static path = '/reports'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.thisMonthButton = this.page.getByRole('button', { name: 'This month', exact: true })
    this.lastButton = this.page.getByRole('button', { name: 'Last 7 days', exact: true })
    this.lastButton2 = this.page.getByRole('button', { name: 'Last 30 days', exact: true })
    this.thisYearButton = this.page.getByRole('button', { name: 'This year', exact: true })
    this.fromInput = this.main.locator('div:has(> label:text-is("From")) input').nth(0) // 1 of 2 alike
    this.openCalendarButton = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0) // 1 of 2 alike
    this.fromInput2 = this.main.locator('div:has(> label:text-is("From")) input').nth(1) // 2 of 2 alike
    this.openCalendarButton2 = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1) // 2 of 2 alike
    this.fromSelect = this.page.locator('div:has(> label:text-is("From")) select')
    this.downloadXlsxButton = this.page.getByRole('button', { name: 'Download .xlsx', exact: true })
    this.downloadPdfButton = this.page.getByRole('button', { name: 'Download .pdf', exact: true })
    // </locators>
  }
}
