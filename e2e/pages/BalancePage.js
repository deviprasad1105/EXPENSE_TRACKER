import { BasePage } from './BasePage.js'

/** Balance: money received (/funds) */
export class BalancePage extends BasePage {
  static path = '/funds'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.dateInput = this.page.locator('div:has(> label:text-is("Date")) input')
    this.openCalendarButton = this.page.getByRole('button', { name: 'Open calendar', exact: true })
    this.amountInput = this.page.locator('div:has(> label:text-is("Amount")) input[type=number]')
    this.categorySelect = this.page.locator('div:has(> label:text-is("Category")) select')
    this.receivedFromInput = this.page.locator('div:has(> label:text-is("Received from")) input')
    this.noteInput = this.page.locator('div:has(> label:text-is("Note")) input')
    this.receivedInSelect = this.page.locator('div:has(> label:text-is("Received in")) select')
    this.addFundsButton = this.page.getByRole('button', { name: 'Add funds', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.historyTable = this.main.locator('.card', { has: this.page.getByRole('heading', { name: 'History', exact: true }) }).locator('table')
    this.historyRow = (text) => this.historyTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.historyRowCategoryOfSelect = (text) => this.historyRow(text).getByRole('combobox', { name: /^Category of/ })
    this.historyRowDeleteButton = (text) => this.historyRow(text).getByRole('button', { name: 'Delete', exact: true })
    // </locators>
  }
}
