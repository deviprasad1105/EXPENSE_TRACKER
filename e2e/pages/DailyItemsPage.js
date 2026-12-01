import { BasePage } from './BasePage.js'

/** Daily items (/items) */
export class DailyItemsPage extends BasePage {
  static path = '/items'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.nameInput = this.page.locator('div:has(> label:text-is("Name")) input')
    this.categoryInput = this.page.locator('div:has(> label:text-is("Category")) input')
    this.pricePerUnitInput = this.page.locator('div:has(> label:text-is("Price per unit")) input[type=number]')
    this.defaultQuantityInput = this.page.locator('div:has(> label:text-is("Default quantity")) input[type=number]')
    this.displayOrderInput = this.page.locator('div:has(> label:text-is("Display order")) input[type=number]')
    this.constantPriceCheckbox = this.page.getByLabel('Constant price', { exact: true })
    this.activeCheckbox = this.page.getByLabel('Active', { exact: true })
    this.addItemButton = this.page.getByRole('button', { name: 'Add item', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.dailyItemsTable = this.main.locator('table')
    this.dailyItemsRow = (text) => this.dailyItemsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.dailyItemsRowEditButton = (text) => this.dailyItemsRow(text).getByRole('button', { name: 'Edit', exact: true })
    this.dailyItemsRowDisableButton = (text) => this.dailyItemsRow(text).getByRole('button', { name: 'Disable', exact: true })
    this.dailyItemsRowDeleteButton = (text) => this.dailyItemsRow(text).getByRole('button', { name: 'Delete', exact: true })

    // An item being edited (its Edit button): after `locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })`
    this.editItem = {
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      updateItemButton: this.page.getByRole('button', { name: 'Update item', exact: true }),
      editButton: this.page.getByRole('button', { name: 'Edit', exact: true }),
      disableButton: this.page.getByRole('button', { name: 'Disable', exact: true }),
      deleteButton: this.page.getByRole('button', { name: 'Delete', exact: true }),
    }
    // </locators>
  }
}
