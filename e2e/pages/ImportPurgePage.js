import { BasePage } from './BasePage.js'

/** Purge records (/import/purge) */
export class ImportPurgePage extends BasePage {
  static path = '/import/purge'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.newImportButton = this.page.getByRole('button', { name: 'New import', exact: true })
    this.purgeButton = this.page.getByRole('button', { name: 'Purge', exact: true })
    this.importHistoryButton = this.page.getByRole('button', { name: 'Import history', exact: true })
    this.fromInput = this.page.locator('#purge-from')
    this.openCalendarButton = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0) // 1 of 2 alike
    this.toInput = this.page.locator('#purge-to')
    this.openCalendarButton2 = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1) // 2 of 2 alike
    this.accountSelect = this.page.locator('#purge-account')
    this.purgeAndReImportLink = this.page.getByRole('link', { name: 'Purge & re-import', exact: true })
    // </locators>
  }
}
