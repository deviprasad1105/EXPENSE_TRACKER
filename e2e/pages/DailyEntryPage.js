import { BasePage } from './BasePage.js'

/** Daily entry (/daily) */
export class DailyEntryPage extends BasePage {
  static path = '/daily'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.dateInput = this.page.locator('div:has(> label:text-is("Date")) input')
    this.openCalendarButton = this.page.getByRole('button', { name: 'Open calendar', exact: true })
    this.manageItemsLink = this.page.getByRole('link', { name: 'Manage items', exact: true })
    this.addExtraItemButton = this.page.getByRole('button', { name: 'Add extra item', exact: true })
    this.paidFromSelect = this.page.locator('div:has(> label:text-is("Paid from")) select')
    this.confirmAndSaveButton = this.page.getByRole('button', { name: 'Confirm & Save', exact: true })
    this.expensesLink = this.main.getByRole('link', { name: 'Expenses', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.dailyItemsTable = this.main.locator('.card', { has: this.page.getByRole('heading', { name: 'Daily items', exact: true }) }).locator('table')
    this.dailyItemsRow = (text) => this.dailyItemsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.dailyItemsRowIncludeCheckbox = (text) => this.dailyItemsRow(text).getByRole('checkbox', { name: /^Include/ })
    this.dailyItemsRowQtyInput = (text) => this.dailyItemsRow(text).locator('td').nth(4).locator('input[type=number]')
    this.dailyItemsRowAmountInput = (text) => this.dailyItemsRow(text).locator('td').nth(5).locator('input[type=number]')
    // </locators>
  }
}
