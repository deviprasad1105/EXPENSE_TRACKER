import { BasePage } from './BasePage.js'

/** Investments (/accounting/reports?r=investments) */
export class InvestmentsPage extends BasePage {
  static path = '/accounting/reports?r=investments'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.reportTabs = this.page.getByRole('tablist', { name: 'Report', exact: true })
    this.addInvestmentButton = this.page.getByRole('button', { name: 'Add investment', exact: true })
    this.collapseButton = this.main.getByRole('button', { name: 'Collapse', exact: true }).nth(0) // 1 of 4 alike
    this.addButton = this.page.getByRole('button', { name: 'Add…', exact: true })
    this.notAnInvestmentButton = this.page.getByRole('button', { name: 'Not an investment', exact: true })
    this.collapseButton2 = this.main.getByRole('button', { name: 'Collapse', exact: true }).nth(1) // 2 of 4 alike
    this.expandAllButton = this.page.getByRole('button', { name: 'Expand all', exact: true })
    this.collapseAllButton = this.page.getByRole('button', { name: 'Collapse all', exact: true })
    this.collapseButton3 = this.main.getByRole('button', { name: 'Collapse', exact: true }).nth(2) // 3 of 4 alike
    this.collapseButton4 = this.main.getByRole('button', { name: 'Collapse', exact: true }).nth(3) // 4 of 4 alike

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.investmentsTable = this.main.locator('table')
    this.investmentsRow = (text) => this.investmentsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.investmentsRowEditButton = (text) => this.investmentsRow(text).getByRole('button', { name: 'Edit', exact: true })
    this.investmentsRowDeleteButton = (text) => this.investmentsRow(text).getByRole('button', { name: 'Delete', exact: true })

    // Adding an investment (pop-up): after `getByRole('button', { name: 'Add investment', exact: true })`
    this.addInvestment = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      typeSelect: this.page.locator('div:has(> label:text-is("Type")) select'),
      nameInput: this.page.locator('div:has(> label:text-is("Name")) input'),
      heldAtInput: this.page.locator('div:has(> label:text-is("Held at")) input'),
      symbolInput: this.page.locator('div:has(> label:text-is("Symbol")) input'),
      unitsInput: this.page.locator('div:has(> label:text-is("Units")) input[type=number]'),
      amountInvestedInput: this.page.locator('div:has(> label:text-is("Amount invested")) input[type=number]'),
      currentValueInput: this.page.locator('div:has(> label:text-is("Current value")) input[type=number]'),
      valueAsOfInput: this.page.locator('div:has(> label:text-is("Value as of")) input[type=date]'),
      partOfSelect: this.page.locator('div:has(> label:text-is("Part of")) select'),
      noteInput: this.page.locator('div:has(> label:text-is("Note")) input'),
      stillHeldOffOnceCheckbox: this.page.getByLabel('Still held (off once sold)', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      addButton: this.page.getByRole('button', { name: 'Add', exact: true }),
    }

    // A holding being edited (pop-up): after `locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })`
    this.editHolding = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      typeSelect: this.page.locator('div:has(> label:text-is("Type")) select'),
      nameInput: this.page.locator('div:has(> label:text-is("Name")) input'),
      heldAtInput: this.page.locator('div:has(> label:text-is("Held at")) input'),
      symbolInput: this.page.locator('div:has(> label:text-is("Symbol")) input'),
      unitsInput: this.page.locator('div:has(> label:text-is("Units")) input[type=number]'),
      amountInvestedInput: this.page.locator('div:has(> label:text-is("Amount invested")) input[type=number]'),
      currentValueInput: this.page.locator('div:has(> label:text-is("Current value")) input[type=number]'),
      valueAsOfInput: this.page.locator('div:has(> label:text-is("Value as of")) input[type=date]'),
      partOfSelect: this.page.locator('div:has(> label:text-is("Part of")) select'),
      noteInput: this.page.locator('div:has(> label:text-is("Note")) input'),
      stillHeldOffOnceCheckbox: this.page.getByLabel('Still held (off once sold)', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      saveButton: this.page.getByRole('button', { name: 'Save', exact: true }),
    }

    // Adding a payment (a SIP…) to a holding (pop-up): after `getByRole('button', { name: 'Add…', exact: true })`
    this.addPayment = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      existingOrNewTabs: this.page.getByRole('tablist', { name: 'Existing or new', exact: true }),
      goesIntoSelect: this.page.locator('div:has(> label:text-is("Goes into")) select'),
      unitsBoughtInput: this.page.locator('div:has(> label:text-is("Units bought")) input[type=number]'),
      notAnInvestmentButton: this.page.locator('.modal').getByRole('button', { name: 'Not an investment', exact: true }),
      laterButton: this.page.getByRole('button', { name: 'Later', exact: true }),
      addButton: this.page.getByRole('button', { name: 'Add', exact: true }),
    }
    // </locators>
  }
}
