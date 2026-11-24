import { BasePage } from './BasePage.js'

/** Accounting: vouchers (/accounting/vouchers) */
export class VouchersPage extends BasePage {
  static path = '/accounting/vouchers'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.financialYearSelect = this.page.getByRole('combobox', { name: 'Financial year', exact: true })
    this.newVoucherButton = this.page.getByRole('button', { name: 'New voucher', exact: true })
    this.voucherTypeSelect = this.page.getByRole('combobox', { name: 'Voucher type', exact: true })
    this.originSelect = this.page.getByRole('combobox', { name: 'Origin', exact: true })
    this.hideReversedPairsInput = this.page.getByPlaceholder('Search narration or invoice no.', { exact: true })
    this.hideReversedPairsCheckbox = this.page.getByLabel('Hide reversed pairs', { exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.vouchersTable = this.main.locator('table')
    this.vouchersRow = (text) => this.vouchersTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.vouchersRowShowLinesButton = (text) => this.vouchersRow(text).getByRole('button', { name: 'Show lines', exact: true })

    // A new voucher (pop-up): after `getByRole('button', { name: 'New voucher', exact: true })`
    this.newVoucher = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      voucherTypeTabs: this.page.getByRole('tablist', { name: 'Voucher type', exact: true }),
      paymentButton: this.page.getByRole('button', { name: 'Payment', exact: true }),
      receiptButton: this.page.getByRole('button', { name: 'Receipt', exact: true }),
      contraButton: this.page.getByRole('button', { name: 'Contra', exact: true }),
      journalButton: this.page.getByRole('button', { name: 'Journal', exact: true }),
      salesButton: this.page.getByRole('button', { name: 'Sales', exact: true }),
      purchaseButton: this.page.getByRole('button', { name: 'Purchase', exact: true }),
      dateInput: this.page.locator('div:has(> label:text-is("Date")) input'),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
      narrationInput: this.page.locator('div:has(> label:text-is("Narration")) input'),
      addLineButton: this.page.getByRole('button', { name: 'Add line', exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      postVoucherButton: this.page.getByRole('button', { name: 'Post voucher', exact: true }),
    }
    // </locators>
  }
}
