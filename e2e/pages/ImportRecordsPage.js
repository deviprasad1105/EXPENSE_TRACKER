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

    // Typing records in instead of a file: after `getByRole('button', { name: 'Type records instead', exact: true })`
    this.typeRecords = {
      accountForTheseRecordsSelect: this.page.locator('div:has(> label:text-is("Account for these records")) select'),
      allButton: this.page.getByRole('button', { name: 'All 1', exact: true }),
      readyButton: this.page.getByRole('button', { name: 'Ready 0', exact: true }),
      needsAttentionButton: this.page.getByRole('button', { name: 'Needs attention 1', exact: true }),
      alreadyImportedButton: this.page.getByRole('button', { name: 'Already imported 0', exact: true }),
      possibleDuplicatesButton: this.page.getByRole('button', { name: 'Possible duplicates 0', exact: true }),
      transfersButton: this.page.getByRole('button', { name: 'Transfers 0', exact: true }),
      leftOutButton: this.page.getByRole('button', { name: 'Left out 0', exact: true }),
      statementMismatchButton: this.page.getByRole('button', { name: 'Statement mismatch 0', exact: true }),
      addARecordButton: this.page.getByRole('button', { name: 'Add a record', exact: true }),
      importButton: this.page.getByRole('button', { name: 'Import 0 record(s)', exact: true }),
    }
    // </locators>
  }
}
