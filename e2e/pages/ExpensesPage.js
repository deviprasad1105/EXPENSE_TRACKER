import { BasePage } from './BasePage.js'

/** Expenses: money sent and received (/expenses) */
export class ExpensesPage extends BasePage {
  static path = '/expenses'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.sentOrReceivedTabs = this.page.getByRole('tablist', { name: 'Sent or received', exact: true })
    this.periodSelect = this.page.getByRole('combobox', { name: 'Period', exact: true })
    this.fromInput = this.page.getByRole('textbox', { name: 'From', exact: true })
    this.openCalendarButton = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0) // 1 of 2 alike
    this.toInput = this.page.getByRole('textbox', { name: 'To', exact: true })
    this.openCalendarButton2 = this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1) // 2 of 2 alike
    this.categorySelect = this.page.getByRole('combobox', { name: 'Category', exact: true })
    this.accountSelect = this.page.getByRole('combobox', { name: 'Account', exact: true })
    this.searchDescriptionInput = this.page.getByRole('textbox', { name: 'Search description', exact: true })
    this.addMoneyReceivedLink = this.page.getByRole('link', { name: 'Add money received →', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.expensesTable = this.main.locator('table')
    this.expensesRow = (text) => this.expensesTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.expensesRowEditButton = (text) => this.expensesRow(text).getByRole('button', { name: /^Edit/ })
    this.expensesRowDeleteButton = (text) => this.expensesRow(text).getByRole('button', { name: /^Delete/ })

    // The Received tab: after `getByRole('tab', { name: 'Received', exact: true })`
    this.received = {
      clearFiltersButton: this.page.getByRole('button', { name: 'Clear filters', exact: true }),
    }

    // A row being edited (its Edit button): after `locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })`
    this.editRow = {
      openCalendarButton: this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(0), // 1 of 3 alike
      openCalendarButton2: this.main.getByRole('button', { name: 'Open calendar', exact: true }).nth(1), // 2 of 3 alike
      categorySelect: this.main.getByRole('combobox', { name: 'Category', exact: true }).nth(0), // 1 of 2 alike
      ddMmmmYyyyInput: this.page.getByRole('textbox', { name: 'DD MMMM YYYY', exact: true }),
      openCalendarButton3: this.page.locator('tbody td:nth-child(1) button'),
      textboxInput: this.main.locator('tbody td:nth-child(3) input').nth(0), // 1 of 2 alike
      noteInput: this.page.getByRole('textbox', { name: 'Note', exact: true }),
      categorySelect2: this.page.locator('tbody td:nth-child(4) select'),
      spinbuttonInput: this.main.locator('tbody td:nth-child(6) input[type=number]').nth(0), // 1 of 2 alike
      spinbuttonInput2: this.main.locator('tbody td:nth-child(6) input[type=number]').nth(1), // 2 of 2 alike
      saveButton: this.page.getByRole('button', { name: 'Save', exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
    }
    // </locators>
  }
}
