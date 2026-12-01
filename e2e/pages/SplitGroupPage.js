import { BasePage } from './BasePage.js'

/** A split group's page (open it from Split bills) (/splits) */
export class SplitGroupPage extends BasePage {
  static path = '/splits'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.allGroupsLink = this.page.getByRole('link', { name: 'All groups', exact: true })
    this.addBillButton = this.page.getByRole('button', { name: 'Add bill', exact: true })
    this.recordPaymentButton = this.page.getByRole('button', { name: 'Record payment', exact: true })
    this.editGroupButton = this.page.getByRole('button', { name: 'Edit group', exact: true })
    this.deleteGroupButton = this.page.getByRole('button', { name: 'Delete group', exact: true })
    this.billsButton = this.page.getByRole('button', { name: 'Bills', exact: true })
    this.balancesButton = this.page.getByRole('button', { name: 'Balances', exact: true })
    this.membersButton = this.page.getByRole('button', { name: 'Members', exact: true })
    this.paymentsButton = this.page.getByRole('button', { name: 'Payments', exact: true })
    // </locators>
  }

  /** Opens Split bills, then the group called `groupName` (by default the seed data's group). */
  async open(groupName = 'Test trip') {
    await super.open()
    await this.page.locator('main').getByRole('link').filter({ hasText: groupName }).first().click()
    await this.page.waitForLoadState('networkidle')
    return this
  }
}
