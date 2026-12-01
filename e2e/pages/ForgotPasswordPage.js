import { BasePage } from './BasePage.js'

/** Forgot password (/forgot-password) */
export class ForgotPasswordPage extends BasePage {
  static path = '/forgot-password'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.usernameOrEmailInput = this.page.locator('#username')
    this.sendResetEmailButton = this.page.getByRole('button', { name: 'Send reset email', exact: true })
    this.backToSignInLink = this.page.getByRole('link', { name: 'Back to sign in', exact: true })
    // </locators>
  }
}
