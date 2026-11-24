import { BasePage } from './BasePage.js'

/** Settings (/settings) */
export class SettingsPage extends BasePage {
  static path = '/settings'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.lightButton = this.page.getByRole('button', { name: 'Light', exact: true })
    this.darkButton = this.page.getByRole('button', { name: 'Dark', exact: true })
    this.elementFile = this.page.locator('input[type=file]')
    this.uploadButton = this.page.getByRole('button', { name: 'Upload', exact: true })
    this.addAccountButton = this.page.getByRole('button', { name: 'Add account', exact: true })
    this.askWhichAccountForCheckbox = this.page.getByRole('checkbox', { name: 'Ask which account for each expense', exact: true })
    this.addBudgetButton = this.page.getByRole('button', { name: 'Add budget', exact: true })
    this.expenseOrIncomeCategoriesTabs = this.page.getByRole('tablist', { name: 'Expense or income categories', exact: true })
    this.newCategoryInput = this.page.locator('div:has(> label:text-is("New category")) input')
    this.addCategoryButton = this.page.getByRole('button', { name: 'Add category', exact: true })
    this.hideBillsButton = this.page.getByRole('button', { name: 'Hide Bills', exact: true })
    this.hideEntertainmentButton = this.page.getByRole('button', { name: 'Hide Entertainment', exact: true })
    this.hideFoodButton = this.page.getByRole('button', { name: 'Hide Food', exact: true })
    this.hideGeneralButton = this.page.getByRole('button', { name: 'Hide General', exact: true })
    this.hideGroceriesButton = this.page.getByRole('button', { name: 'Hide Groceries', exact: true })
    this.hideHealthButton = this.page.getByRole('button', { name: 'Hide Health', exact: true })
    this.hideShoppingButton = this.page.getByRole('button', { name: 'Hide Shopping', exact: true })
    this.hideSmokingButton = this.page.getByRole('button', { name: 'Hide Smoking', exact: true })
    this.hideSnacksButton = this.page.getByRole('button', { name: 'Hide Snacks', exact: true })
    this.hideTransportButton = this.page.getByRole('button', { name: 'Hide Transport', exact: true })
    this.addAliasButton = this.page.getByRole('button', { name: 'Add alias', exact: true })
    this.sentOrReceivedTabs = this.page.getByRole('tablist', { name: 'Sent or received', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All (0)', exact: true })
    this.sentButton = this.page.getByRole('button', { name: 'Sent (0)', exact: true })
    this.receivedButton = this.page.getByRole('button', { name: 'Received (0)', exact: true })
    this.openTheTrackerLink = this.page.getByRole('link', { name: 'Open the tracker →', exact: true })
    this.trackMyUpiPaymentsCheckbox = this.page.getByRole('checkbox', { name: 'Track my UPI payments', exact: true })
    this.addUpiIdButton = this.page.getByRole('button', { name: 'Add UPI ID', exact: true })
    this.makeLinkButton = this.page.getByRole('button', { name: 'Make link', exact: true })
    this.showTheTourWhenCheckbox = this.page.getByRole('checkbox', { name: 'Show the tour when I sign in', exact: true })
    this.startTourButton = this.page.getByRole('button', { name: 'Start tour', exact: true })
    this.turnOnButton = this.page.getByRole('button', { name: 'Turn on', exact: true })
    this.signOutOfAllButton = this.page.getByRole('button', { name: 'Sign out of all devices', exact: true })
    // </locators>
  }
}
