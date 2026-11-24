import { BasePage } from './BasePage.js'

/** UPI tracker (/upi) */
export class UpiTrackerPage extends BasePage {
  static path = '/upi'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.el7DaysButton = this.page.getByRole('button', { name: '7 days', exact: true })
    this.el30DaysButton = this.page.getByRole('button', { name: '30 days', exact: true })
    this.el90DaysButton = this.page.getByRole('button', { name: '90 days', exact: true })
    this.settingsUpiTrackerLink = this.main.getByRole('link', { name: 'Settings → UPI tracker', exact: true }).nth(0) // 1 of 2 alike
    this.settingsUpiTrackerLink2 = this.main.getByRole('link', { name: 'Settings → UPI tracker', exact: true }).nth(1) // 2 of 2 alike
    this.openTheGuidePdfLink = this.page.getByRole('link', { name: 'Open the guide (PDF)', exact: true })
    this.eGRsInput = this.page.getByRole('textbox', { name: 'e.g. Rs.250.00 debited from a/c **1234 on 05-11-26 to VPA ramesh@ybl (UPI Ref No 412345678901).', exact: true })
    this.recordButton = this.page.getByRole('button', { name: 'Record', exact: true })
    this.expensesLink = this.main.getByRole('link', { name: 'Expenses', exact: true })
    this.balanceLink = this.main.getByRole('link', { name: 'Balance', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All', exact: true })
    this.noAliasButton = this.page.getByRole('button', { name: 'No alias', exact: true })
    this.notRecordedButton = this.page.getByRole('button', { name: 'Not recorded', exact: true })
    // (1 element(s) had no locator that finds only them: see the capture's output)
    // </locators>
  }
}
