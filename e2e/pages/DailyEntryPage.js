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
    this.confirmSaveButton = this.page.getByRole('button', { name: 'Confirm & Save', exact: true })
    this.expensesLink = this.main.getByRole('link', { name: 'Expenses', exact: true })
    // </locators>
  }
}
