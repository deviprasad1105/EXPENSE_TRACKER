import { BasePage } from './BasePage.js'

/** Investments (/accounting/reports?r=investments) */
export class InvestmentsPage extends BasePage {
  static path = '/accounting/reports?r=investments'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.reportTabs = this.page.getByRole('tablist', { name: 'Report', exact: true })
    this.addInvestmentButton = this.page.getByRole('button', { name: 'Add investment', exact: true })
    this.settingsBankAccountsLink = this.page.getByRole('link', { name: 'Settings → Bank accounts', exact: true })
    // </locators>
  }
}
