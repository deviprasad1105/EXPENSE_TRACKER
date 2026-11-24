import { BasePage } from './BasePage.js'

/** Expenses: money sent and received (/expenses) */
export class ExpensesPage extends BasePage {
  static path = '/expenses'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.sentOrReceivedTabs = this.page.getByRole('tablist', { name: 'Sent or received', exact: true })
    this.periodSelect = this.page.getByRole('combobox', { name: 'Period', exact: true })
    this.fromInput = this.page.getByRole('textbox', { name: 'From', exact: true })
    this.openCalendarButton = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0) // 1 of 2 alike
    this.toInput = this.page.getByRole('textbox', { name: 'To', exact: true })
    this.openCalendarButton2 = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1) // 2 of 2 alike
    this.categorySelect = this.page.getByRole('combobox', { name: 'Category', exact: true })
    this.searchDescriptionInput = this.page.getByRole('textbox', { name: 'Search description', exact: true })
    this.addMoneyReceivedLink = this.page.getByRole('link', { name: 'Add money received →', exact: true })
    // </locators>
  }
}
