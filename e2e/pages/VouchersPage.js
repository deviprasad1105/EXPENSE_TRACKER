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
    // </locators>
  }
}
