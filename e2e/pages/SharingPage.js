import { BasePage } from './BasePage.js'

/** Sharing (/sharing) */
export class SharingPage extends BasePage {
  static path = '/sharing'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.theirUsernameInput = this.page.getByRole('textbox', { name: 'Their username', exact: true })
    this.shareButton = this.page.getByRole('button', { name: 'Share', exact: true })
    // </locators>
  }
}
