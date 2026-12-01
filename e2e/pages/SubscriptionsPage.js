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
    this.allButton = this.page.getByRole('button', { name: 'All (1)', exact: true })
    this.activeButton = this.page.getByRole('button', { name: 'Active (1)', exact: true })
    this.pausedButton = this.page.getByRole('button', { name: 'Paused (0)', exact: true })
    this.selectAllCheckbox = this.page.getByRole('checkbox', { name: 'Select all', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.subscriptionsTable = this.main.locator('table')
    this.subscriptionsRow = (text) => this.subscriptionsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.subscriptionsRowSelectCheckbox = (text) => this.subscriptionsRow(text).getByRole('checkbox', { name: /^Select/ })
    this.subscriptionsRowOnCheckbox = (text) => this.subscriptionsRow(text).locator('td').nth(1).locator('input[type=checkbox]')
    this.subscriptionsRowChargeHistoryButton = (text) => this.subscriptionsRow(text).getByRole('button', { name: 'Charge history', exact: true })
    this.subscriptionsRowEditButton = (text) => this.subscriptionsRow(text).getByRole('button', { name: 'Edit', exact: true })
    this.subscriptionsRowDeleteButton = (text) => this.subscriptionsRow(text).getByRole('button', { name: 'Delete', exact: true })

    // Adding a subscription: after `getByRole('button', { name: 'Add subscription', exact: true })`
    this.addSubscription = {
      addSubscriptionButton: this.main.getByRole('button', { name: 'Add subscription', exact: true }).nth(0), // 1 of 2 alike
    }

    // A subscription being edited: after `locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })`
    this.editSubscription = {
      checkbox: this.page.locator('tbody td:nth-child(2) input[type=checkbox]'),
      chargeHistoryButton: this.page.getByRole('button', { name: 'Charge history', exact: true }),
      editButton: this.page.getByRole('button', { name: 'Edit', exact: true }),
      deleteButton: this.page.getByRole('button', { name: 'Delete', exact: true }),
    }

    // A subscription's charges: after `locator('main tbody tr').first().getByRole('button', { name: /^Charge history/ })`
    this.chargeHistory = {
      checkbox: this.page.locator('tbody td:nth-child(2) input[type=checkbox]'),
      chargeHistoryButton: this.page.getByRole('button', { name: 'Charge history', exact: true }),
      editButton: this.page.getByRole('button', { name: 'Edit', exact: true }),
      deleteButton: this.page.getByRole('button', { name: 'Delete', exact: true }),
    }

    // The Bills tab: after `getByRole('tab', { name: 'Bills', exact: true })`
    this.bills = {
      addBillButton: this.page.getByRole('button', { name: 'Add bill', exact: true }),
    }
    // </locators>
  }
}
