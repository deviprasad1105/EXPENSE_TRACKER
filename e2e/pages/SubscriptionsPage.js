import { BasePage } from './BasePage.js'

/** Bills & subscriptions (/subscriptions) */
export class SubscriptionsPage extends BasePage {
  static path = '/subscriptions'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.findMySubscriptionsButton = this.page.getByRole('button', { name: 'Find my subscriptions', exact: true })
    this.addSubscriptionButton = this.page.getByRole('button', { name: 'Add subscription', exact: true })
    this.billsOrSubscriptionsTabs = this.page.getByRole('tablist', { name: 'Bills or subscriptions', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All (0)', exact: true })
    this.activeButton = this.page.getByRole('button', { name: 'Active (0)', exact: true })
    this.pausedButton = this.page.getByRole('button', { name: 'Paused (0)', exact: true })
    this.selectAllCheckbox = this.page.getByRole('checkbox', { name: 'Select all', exact: true })
    // </locators>
  }
}
