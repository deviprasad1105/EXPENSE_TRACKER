import { BasePage } from './BasePage.js'

/** Auto tracking (/auto-tracking) */
export class AutoTrackingPage extends BasePage {
  static path = '/auto-tracking'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.autoTrackingOnCheckbox = this.page.getByRole('checkbox', { name: 'Auto-tracking on', exact: true })
    this.askMeFirstButton = this.page.getByRole('button', { name: 'Ask me first', exact: true })
    this.recordAutomaticallyButton = this.page.getByRole('button', { name: 'Record automatically', exact: true })
    this.onlyTransactionsFromInput = this.page.locator('#at-since')
    this.saveButton = this.page.getByRole('button', { name: 'Save', exact: true })
    this.profileLink = this.main.getByRole('link', { name: 'Profile', exact: true })
    this.settingsUpiTrackerLink = this.page.getByRole('link', { name: 'Settings → UPI tracker', exact: true })
    this.iphoneBankEmailsSteps = this.page.getByText('iPhone: also read bank emails (payments of ₹500 or less)', { exact: true })
    this.settingsBankAccountsLink = this.page.getByRole('link', { name: 'Settings → Bank accounts', exact: true })
    this.eGInrInput = this.page.getByRole('textbox', { name: 'e.g. INR 250.00 debited from A/c no. XX1234 on 17-11-26 UPI/P2M/631234567890/SWIGGY. Not you? Call 1800…', exact: true })
    this.senderOptionalInput = this.page.locator('div:has(> label:text-is("Sender (optional)")) input')
    this.readAndRecordButton = this.page.getByRole('button', { name: 'Read and record', exact: true })
    this.expensesLink = this.main.getByRole('link', { name: 'Expenses', exact: true })
    this.balanceLink = this.main.getByRole('link', { name: 'Balance', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All', exact: true })
    this.recordedButton = this.page.getByRole('button', { name: 'Recorded', exact: true })
    this.skippedButton = this.page.getByRole('button', { name: 'Skipped', exact: true })
    // One per skipped message the app could read an amount from: puts it back in To review
    this.reviewAgainButtons = this.page.getByRole('button', { name: 'Review again', exact: true })
    // </locators>
  }
}
