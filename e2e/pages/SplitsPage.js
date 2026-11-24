import { BasePage } from './BasePage.js'

/** Split bills (/splits) */
export class SplitsPage extends BasePage {
  static path = '/splits'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.newGroupButton = this.page.getByRole('button', { name: 'New group', exact: true })

    // Creating a group (pop-up): after `getByRole('button', { name: 'New group', exact: true })`
    this.newGroup = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      groupNameInput: this.page.locator('div:has(> label:text-is("Group name")) input'),
      descriptionInput: this.page.locator('div:has(> label:text-is("Description")) input'),
      membersInput: this.page.locator('div:has(> label:text-is("Members")) input'),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      createGroupButton: this.page.getByRole('button', { name: 'Create group', exact: true }),
    }
    // </locators>
  }
}
