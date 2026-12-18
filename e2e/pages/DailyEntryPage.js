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
    this.manageItemsButton = this.page.getByRole('button', { name: 'Manage items', exact: true })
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
    this.dayExpensesTable = this.main.locator('.card', { has: this.page.getByRole('heading', { name: /^All expenses ·/ }) }).locator('table')
    this.dayExpensesRow = (text) => this.dayExpensesTable.locator('tbody tr', { hasText: text }) // the row that contains `text`

    // Your daily items (pop-up, its Manage items button)
    const modal = page.locator('.modal')
    this.manageItems = {
      priceInput: modal.getByLabel('Price for one', { exact: true }),
      categoryTile: (name) => modal.getByRole('radiogroup', { name: 'Category' }).getByRole('radio', { name, exact: true }),
      moreCategoriesSelect: modal.getByLabel('More categories', { exact: true }),
      nameInput: modal.locator('div:has(> label:text-is("What is it? (optional)")) input'),
      quantityButton: (n) => modal.locator('div:has(> label:text-is("How many a day")) button', { hasText: String(n) }),
      otherQuantityInput: modal.getByLabel('Another quantity', { exact: true }),
      samePriceButton: modal.getByRole('button', { name: 'Same every day', exact: true }),
      priceChangesButton: modal.getByRole('button', { name: "Changes, I'll type it", exact: true }),
      addItemButton: modal.getByRole('button', { name: 'Add item', exact: true }),
      closeButton: modal.getByRole('button', { name: 'Close', exact: true }),
      itemsTable: modal.locator('table'),
      itemsRow: (text) => modal.locator('table tbody tr', { hasText: text }),
      itemsRowEditButton: (text) => modal.locator('table tbody tr', { hasText: text }).getByRole('button', { name: 'Edit', exact: true }),
      itemsRowDisableButton: (text) => modal.locator('table tbody tr', { hasText: text }).getByRole('button', { name: 'Disable', exact: true }),
      itemsRowDeleteButton: (text) => modal.locator('table tbody tr', { hasText: text }).getByRole('button', { name: 'Delete', exact: true }),
    }
    // A daily item being edited (in the pop-up)
    this.editItem = {
      cancelButton: modal.getByRole('button', { name: 'Cancel', exact: true }),
      updateItemButton: modal.getByRole('button', { name: 'Update item', exact: true }),
    }
    // </locators>
  }
}
