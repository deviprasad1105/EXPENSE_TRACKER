import { BasePage } from './BasePage.js'

/** Create an account (/register) */
export class RegisterPage extends BasePage {
  static path = '/register'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.fullNameInput = this.page.locator('div:has(> label:text-is("Full name")) input')
    this.usernameInput = this.page.locator('div:has(> label:text-is("Username")) input')
    this.passwordInput = this.page.locator('div:has(> label:text-is("Password")) input[type=password]')
    this.showPasswordButton = this.page.getByRole('button', { name: 'Show password', exact: true })
    this.emailInput = this.page.locator('div:has(> label:text-is("Email")) input[type=email]')
    this.managerSUsernameOptionalInput = this.page.locator('div:has(> label:text-is("Manager’s username (optional)")) input')
    this.createAccountButton = this.page.getByRole('button', { name: 'Create account', exact: true })
    this.signInLink = this.page.getByRole('link', { name: 'Sign in', exact: true })
    // </locators>
  }
}
