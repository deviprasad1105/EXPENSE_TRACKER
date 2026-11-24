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
    this.addFundsButton = this.page.getByRole('button', { name: 'Add funds', exact: true })
    // </locators>
  }
}
