import { BasePage } from './BasePage.js'

/** Dashboard (/) */
export class DashboardPage extends BasePage {
  static path = '/'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.previousMonthButton = this.page.getByRole('button', { name: 'Previous month', exact: true })
    this.monthSelect = this.page.getByRole('combobox', { name: 'Month', exact: true })
    this.nextMonthButton = this.page.getByRole('button', { name: 'Next month', exact: true })
    this.manageBudgetButton = this.page.getByRole('button', { name: 'Manage budget', exact: true })
    this.addExpenseLink = this.page.getByRole('link', { name: 'Add expense', exact: true })
    this.setABudgetLink = this.page.getByRole('link', { name: 'Set a budget', exact: true })
    this.beginAnalysisButton = this.page.getByRole('button', { name: 'Begin analysis', exact: true })
    this.seeTheTransactionsLink = this.page.getByRole('link', { name: 'See the transactions', exact: true })
    this.viewAllSubscriptionsLink = this.page.getByRole('link', { name: 'View all subscriptions (0)', exact: true })
    this.editLink = this.page.getByRole('link', { name: 'Edit', exact: true })
    this.whatToCompareTabs = this.page.getByRole('tablist', { name: 'What to compare', exact: true })
    this.manageLink = this.page.getByRole('link', { name: 'Manage', exact: true })
    this.openLink = this.page.getByRole('link', { name: 'Open', exact: true })
    // </locators>
  }
}
