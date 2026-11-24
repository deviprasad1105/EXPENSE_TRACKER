import { BasePage } from './BasePage.js'

/** Import records: new import (/import) */
export class ImportRecordsPage extends BasePage {
  static path = '/import'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.newImportButton = this.page.getByRole('button', { name: 'New import', exact: true })
    this.purgeButton = this.page.getByRole('button', { name: 'Purge', exact: true })
    this.importHistoryButton = this.page.getByRole('button', { name: 'Import history', exact: true })
    this.dropYourFileHereFile = this.page.locator('input[type=file]')
    this.typeRecordsInsteadButton = this.page.getByRole('button', { name: 'Type records instead', exact: true })
    // </locators>
  }
}
