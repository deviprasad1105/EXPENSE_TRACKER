import { BasePage } from '../pages/BasePage.js'

/** The menu, top bar and Add button around every signed-in page (/) */
export class AppShell extends BasePage {
  static path = '/'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.goToOverviewLink = this.page.getByRole('link', { name: 'Go to Overview', exact: true })
    this.collapseTheMenuButton = this.page.getByRole('button', { name: 'Collapse the menu', exact: true })
    this.overviewLink = this.page.locator('[data-tour="nav-dashboard"]')
    this.dailyEntryLink = this.page.locator('[data-tour="nav-daily"]')
    this.expensesLink = this.page.locator('[data-tour="nav-expenses"]')
    this.autoTrackingLink = this.page.locator('[data-tour="nav-autotrack"]')
    this.upiTrackerLink = this.page.locator('[data-tour="nav-upi"]')
    this.splitBillsLink = this.page.locator('[data-tour="nav-splits"]')
    this.billsAndSubscriptionsLink = this.page.locator('[data-tour="nav-subscriptions"]')
    this.myDailyItemsLink = this.page.locator('[data-tour="nav-items"]')
    this.balanceLink = this.page.locator('[data-tour="nav-funds"]')
    this.creditCardsLink = this.page.locator('[data-tour="nav-cards"]')
    this.reportsLink = this.page.locator('[data-tour="nav-reports"]')
    this.importRecordsLink = this.page.locator('[data-tour="nav-import"]')
    this.teamAndSharingLink = this.page.locator('[data-tour="nav-sharing"]')
    this.vouchersLink = this.page.locator('[data-tour="nav-vouchers"]')
    this.chartOfAccountsLink = this.page.locator('[data-tour="nav-ledgers"]')
    this.financialReportsLink = this.page.locator('[data-tour="nav-acc-reports"]')
    this.bankReconciliationLink = this.page.locator('[data-tour="nav-bank"]')
    this.accountingSettingsLink = this.page.locator('[data-tour="nav-acc-settings"]')
    this.notificationsLink = this.page.locator('[data-tour="nav-notifications"]')
    this.profileLink = this.page.locator('[data-tour="nav-profile"]')
    this.settingsLink = this.page.locator('[data-tour="nav-settings"]')
    this.logOutButton = this.page.getByRole('button', { name: 'Log out', exact: true })
    this.homeLink = this.page.getByRole('link', { name: 'Home', exact: true })
    this.toggleDarkModeButton = this.page.getByRole('button', { name: 'Toggle dark mode', exact: true })
    this.notificationsLink2 = this.page.locator('[data-tour="notifications"]')
    this.downloadTheAndroidAppLink = this.page.getByRole('link', { name: 'Download the Android app', exact: true })
    this.accountMenuButton = this.page.locator('[data-tour="user-menu"]')
    this.addOneNowButton = this.page.getByRole('button', { name: 'Add one now', exact: true })
    this.dailyEntryLink2 = this.page.getByRole('link', { name: 'Daily entry →', exact: true })
    this.hideForTodayButton = this.page.getByRole('button', { name: 'Hide for today', exact: true })

    // The account menu (the picture at the top right): after `locator('[data-tour="user-menu"]')`
    this.accountMenu = {
      profileButton: this.page.getByRole('button', { name: 'Profile', exact: true }),
      settingsButton: this.page.getByRole('button', { name: 'Settings', exact: true }),
      takeTheTourButton: this.page.getByRole('button', { name: 'Take the tour', exact: true }),
      logOutButton: this.page.locator('header').getByRole('button', { name: 'Log out', exact: true }),
    }
    // </locators>
  }
}
