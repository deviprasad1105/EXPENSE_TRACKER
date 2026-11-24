import { BasePage } from './BasePage.js'

/** Notifications (/notifications) */
export class NotificationsPage extends BasePage {
  static path = '/notifications'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.markAllAsReadButton = this.page.getByRole('button', { name: 'Mark all as read', exact: true })
    // </locators>
  }
}
