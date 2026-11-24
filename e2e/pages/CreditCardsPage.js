import { BasePage } from './BasePage.js'

/** Credit cards (/cards) */
export class CreditCardsPage extends BasePage {
  static path = '/cards'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.payButton = this.page.getByRole('button', { name: 'Pay', exact: true })
    this.addBillButton = this.page.getByRole('button', { name: 'Add bill', exact: true })
    this.markPaidButton = this.page.getByRole('button', { name: 'Mark paid', exact: true })
    this.remindersAndLimitButton = this.page.getByRole('button', { name: 'Reminders & limit', exact: true })
    this.historyButton = this.page.getByRole('button', { name: 'History', exact: true })

    // Pay a card's bill (its Pay button): after `getByRole('button', { name: 'Pay', exact: true })`
    this.pay = {
      fromSelect: this.page.locator('div:has(> label:text-is("From")) select'),
      amountInput: this.page.locator('div:has(> label:text-is("Amount")) input[type=number]'),
      dateInput: this.page.locator('div:has(> label:text-is("Date")) input[type=date]'),
      recordPaymentButton: this.page.getByRole('button', { name: 'Record payment', exact: true }),
    }

    // Add a card's bill from its statement: after `getByRole('button', { name: 'Add bill', exact: true })`
    this.addBill = {
      dueDateInput: this.page.locator('div:has(> label:text-is("Due date")) input[type=date]'),
      totalDueInput: this.page.locator('div:has(> label:text-is("Total due")) input[type=number]'),
      minimumDueInput: this.page.locator('div:has(> label:text-is("Minimum due")) input[type=number]'),
      statementDateInput: this.page.locator('div:has(> label:text-is("Statement date")) input[type=date]'),
      saveBillButton: this.page.getByRole('button', { name: 'Save bill', exact: true }),
    }

    // A card's reminders and limit: after `getByRole('button', { name: 'Reminders & limit', exact: true })`
    this.reminders = {
      creditLimitInput: this.page.locator('div:has(> label:text-is("Credit limit")) input[type=number]'),
      statementDayInput: this.page.locator('div:has(> label:text-is("Statement day")) input[type=number]'),
      dueDayInput: this.page.locator('div:has(> label:text-is("Due day")) input[type=number]'),
      remindMeDaysBeforeInput: this.page.locator('div:has(> label:text-is("Remind me (days before)")) input[type=number]'),
      remindersNotificationAndEmailCheckbox: this.page.getByLabel('Reminders (notification and email)', { exact: true }),
      saveButton: this.page.getByRole('button', { name: 'Save', exact: true }),
    }
    // </locators>
  }
}
