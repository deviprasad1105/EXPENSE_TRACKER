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
    // </locators>
  }
}
