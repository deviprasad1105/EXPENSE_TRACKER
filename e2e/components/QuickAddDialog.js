import { BasePage } from '../pages/BasePage.js'

/** Quick add (the Add button): one expense or money received (/) */
export class QuickAddDialog extends BasePage {
  static path = '/'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.closeButton = this.page.locator('.modal').getByRole('button', { name: 'Close', exact: true }).nth(0) // 1 of 2 alike
    this.moneyOutOrInTabs = this.page.getByRole('tablist', { name: 'Money out or in', exact: true })
    this.amountInput = this.page.getByRole('spinbutton', { name: 'Amount', exact: true })
    this.categoryGroup = this.page.getByRole('radiogroup', { name: 'Category', exact: true })
    this.moreCategoriesSelect = this.page.getByRole('combobox', { name: 'More categories', exact: true })
    this.whatWasItForInput = this.page.locator('div:has(> label:text-is("What was it for? (optional)")) input')
    this.todayButton = this.page.getByRole('button', { name: 'Today', exact: true })
    this.yesterdayButton = this.page.getByRole('button', { name: 'Yesterday', exact: true })
    this.anotherDateInput = this.page.getByRole('textbox', { name: 'Another date', exact: true })
    this.openCalendarButton = this.page.getByRole('button', { name: 'Open calendar', exact: true })
    this.closeButton2 = this.page.locator('.modal').getByRole('button', { name: 'Close', exact: true }).nth(1) // 2 of 2 alike
    this.saveExpenseButton = this.page.getByRole('button', { name: 'Save expense', exact: true })
    // </locators>
  }
}
