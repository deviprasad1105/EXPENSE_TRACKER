import { BasePage } from './BasePage.js'

/** Sign in (/login) */
export class LoginPage extends BasePage {
  static path = '/login'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.usernameOrEmailInput = this.page.locator('#username')
    this.forgotPasswordLink = this.page.getByRole('link', { name: 'Forgot password?', exact: true })
    this.passwordInput = this.page.locator('#password')
    this.showPasswordButton = this.page.getByRole('button', { name: 'Show password', exact: true })
    this.signInButton = this.page.getByRole('button', { name: 'Sign In', exact: true })
    this.createOneLink = this.page.getByRole('link', { name: 'Create one', exact: true })
    // </locators>
  }
}
