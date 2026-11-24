import { BasePage } from './BasePage.js'

/** Admin (/admin). Administrators only. */
export class AdminPage extends BasePage {
  static path = '/admin'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.usersButton = this.page.getByRole('button', { name: 'Users', exact: true })
    this.usernameRequestsButton = this.page.getByRole('button', { name: 'Username requests', exact: true })
    this.deletionRequestsButton = this.page.getByRole('button', { name: 'Deletion requests', exact: true })
    this.backupsButton = this.page.getByRole('button', { name: 'Backups', exact: true })
    this.settingsButton = this.page.getByRole('button', { name: 'Settings', exact: true })
    this.searchUsersInput = this.page.getByRole('textbox', { name: 'Search users', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All', exact: true })
    this.pendingButton = this.page.getByRole('button', { name: 'Pending', exact: true })
    this.approvedButton = this.page.getByRole('button', { name: 'Approved', exact: true })
    this.rejectedButton = this.page.getByRole('button', { name: 'Rejected', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.adminTable = this.main.locator('table')
    this.adminRow = (text) => this.adminTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.adminRowRoleSelect = (text) => this.adminRow(text).locator('td').nth(2).locator('select')
    this.adminRowPlanCheckbox = (text) => this.adminRow(text).locator('td').nth(3).locator('input[type=checkbox]')
    this.adminRowPlanCheckbox2 = (text) => this.adminRow(text).locator('td').nth(3).locator('input[type=checkbox]').nth(1)
    this.adminRowPlanCheckbox3 = (text) => this.adminRow(text).locator('td').nth(3).locator('input[type=checkbox]').nth(2)
    this.adminRowPlanCheckbox4 = (text) => this.adminRow(text).locator('td').nth(3).locator('input[type=checkbox]').nth(3)
    this.adminRowPlanCheckbox5 = (text) => this.adminRow(text).locator('td').nth(3).locator('input[type=checkbox]').nth(4)
    this.adminRowReportsToSelect = (text) => this.adminRow(text).locator('td').nth(4).locator('select')
    this.adminRowOrganisationSelect = (text) => this.adminRow(text).locator('td').nth(5).locator('select')
    this.adminRowViewTheirDataButton = (text) => this.adminRow(text).getByRole('button', { name: 'View their data', exact: true })
    this.adminRowLockAccountButton = (text) => this.adminRow(text).getByRole('button', { name: 'Lock account', exact: true })
    this.adminRowDeleteAllTheirDataButton = (text) => this.adminRow(text).getByRole('button', { name: 'Delete all their data (backed up)', exact: true })
    this.adminRowDeleteUserBackedUpButton = (text) => this.adminRow(text).getByRole('button', { name: 'Delete user (backed up)', exact: true })

    // The Settings tab: after `getByRole('button', { name: 'Settings', exact: true })`
    this.settings = {
      signUpEmailConfirmationInput: this.page.locator('div:has(> label:text-is("Sign-up email confirmation (minutes)")) input[type=number]'),
      passwordAndUsernameChangesInput: this.page.locator('div:has(> label:text-is("Password and username changes (minutes)")) input[type=number]'),
      saveButton: this.page.getByRole('button', { name: 'Save', exact: true }),
    }
    // </locators>
  }
}
