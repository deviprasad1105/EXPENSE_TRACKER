import { BasePage } from './BasePage.js'

/** Recover a deleted account (/recover-account) */
export class RecoverAccountPage extends BasePage {
  static path = '/recover-account'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.emailOfTheDeletedInput = this.page.locator('#email')
    this.whatDoYouWantGroup = this.page.getByRole('radiogroup', { name: 'What do you want to do?', exact: true })
    this.codeFromYourEmailInput = this.page.locator('div:has(> label:text-is("Code from your email")) input')
    this.sendCodeButton = this.page.getByRole('button', { name: 'Send code', exact: true })
    this.restoreMyAccountButton = this.page.getByRole('button', { name: 'Restore my account', exact: true })
    this.backToSignInLink = this.page.getByRole('link', { name: 'Back to sign in', exact: true })
    // </locators>
  }
}
