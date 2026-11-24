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
    // </locators>
  }
}
