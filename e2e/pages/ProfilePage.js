import { BasePage } from './BasePage.js'

/** Profile (/profile) */
export class ProfilePage extends BasePage {
  static path = '/profile'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.elementFile = this.page.locator('input[type=file]')
    this.uploadPhotoButton = this.page.getByRole('button', { name: 'Upload photo', exact: true })
    this.fullNameInput = this.page.locator('div:has(> label:text-is("Full name")) input')
    this.emailInput = this.page.locator('div:has(> label:text-is("Email")) input[type=email]')
    this.saveChangesButton = this.page.getByRole('button', { name: 'Save changes', exact: true })
    this.newUsernameInput = this.page.locator('div:has(> label:text-is("New username")) input')
    this.confirmWithYourPasswordInput = this.main.locator('div:has(> label:text-is("Confirm with your password")) input[type=password]').nth(0) // 1 of 2 alike
    this.showPasswordButton = this.main.getByRole('button', { name: 'Show password', exact: true }).nth(0) // 1 of 5 alike
    this.codeFromYourEmailInput = this.main.locator('div:has(> label:text-is("Code from your email")) input').nth(0) // 1 of 2 alike
    this.sendCodeButton = this.main.getByRole('button', { name: 'Send code', exact: true }).nth(0) // 1 of 2 alike
    this.changeUsernameButton = this.page.getByRole('button', { name: 'Change username', exact: true })
    this.currentPasswordInput = this.page.locator('div:has(> label:text-is("Current password")) input[type=password]')
    this.showPasswordButton2 = this.main.getByRole('button', { name: 'Show password', exact: true }).nth(1) // 2 of 5 alike
    this.newPasswordInput = this.page.locator('div:has(> label:text-is("New password")) input[type=password]')
    this.showPasswordButton3 = this.main.getByRole('button', { name: 'Show password', exact: true }).nth(2) // 3 of 5 alike
    this.confirmNewPasswordInput = this.page.locator('div:has(> label:text-is("Confirm new password")) input[type=password]')
    this.showPasswordButton4 = this.main.getByRole('button', { name: 'Show password', exact: true }).nth(3) // 4 of 5 alike
    this.codeFromYourEmailInput2 = this.main.locator('div:has(> label:text-is("Code from your email")) input').nth(1) // 2 of 2 alike
    this.sendCodeButton2 = this.main.getByRole('button', { name: 'Send code', exact: true }).nth(1) // 2 of 2 alike
    this.updatePasswordButton = this.page.getByRole('button', { name: 'Update password', exact: true })
    this.reasonOptionalInput = this.page.locator('div:has(> label:text-is("Reason (optional)")) input')
    this.confirmWithYourPasswordInput2 = this.main.locator('div:has(> label:text-is("Confirm with your password")) input[type=password]').nth(1) // 2 of 2 alike
    this.showPasswordButton5 = this.main.getByRole('button', { name: 'Show password', exact: true }).nth(4) // 5 of 5 alike
    this.askToDeleteMyButton = this.page.getByRole('button', { name: 'Ask to delete my account', exact: true })
    // </locators>
  }
}
