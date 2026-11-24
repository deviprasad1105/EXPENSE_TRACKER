import { BasePage } from './BasePage.js'

/** Settings (/settings) */
export class SettingsPage extends BasePage {
  static path = '/settings'

  constructor(page) {
    super(page)
    // <locators> written by tools/capture-locators.js: run `npm run capture` again after the page changes
    this.main = page.locator('main')
    this.lightButton = this.page.getByRole('button', { name: 'Light', exact: true })
    this.darkButton = this.page.getByRole('button', { name: 'Dark', exact: true })
    this.elementFile = this.page.locator('input[type=file]')
    this.uploadButton = this.page.getByRole('button', { name: 'Upload', exact: true })
    this.addAccountButton = this.page.getByRole('button', { name: 'Add account', exact: true })
    this.askWhichAccountForCheckbox = this.page.getByRole('checkbox', { name: 'Ask which account for each expense', exact: true })
    this.newTransferButton = this.page.getByRole('button', { name: 'New transfer', exact: true })
    this.addBudgetButton = this.page.getByRole('button', { name: 'Add budget', exact: true })
    this.expenseOrIncomeCategoriesTabs = this.page.getByRole('tablist', { name: 'Expense or income categories', exact: true })
    this.newCategoryInput = this.page.locator('div:has(> label:text-is("New category")) input')
    this.addCategoryButton = this.page.getByRole('button', { name: 'Add category', exact: true })
    this.hideBillsButton = this.page.getByRole('button', { name: 'Hide Bills', exact: true })
    this.hideEntertainmentButton = this.page.getByRole('button', { name: 'Hide Entertainment', exact: true })
    this.hideFoodButton = this.page.getByRole('button', { name: 'Hide Food', exact: true })
    this.hideGeneralButton = this.page.getByRole('button', { name: 'Hide General', exact: true })
    this.hideGroceriesButton = this.page.getByRole('button', { name: 'Hide Groceries', exact: true })
    this.hideHealthButton = this.page.getByRole('button', { name: 'Hide Health', exact: true })
    this.hideShoppingButton = this.page.getByRole('button', { name: 'Hide Shopping', exact: true })
    this.hideSmokingButton = this.page.getByRole('button', { name: 'Hide Smoking', exact: true })
    this.hideSnacksButton = this.page.getByRole('button', { name: 'Hide Snacks', exact: true })
    this.hideTransportButton = this.page.getByRole('button', { name: 'Hide Transport', exact: true })
    this.addAliasButton = this.page.getByRole('button', { name: 'Add alias', exact: true })
    this.sentOrReceivedTabs = this.page.getByRole('tablist', { name: 'Sent or received', exact: true })
    this.allButton = this.page.getByRole('button', { name: 'All (4)', exact: true })
    this.sentButton = this.page.getByRole('button', { name: 'Sent (3)', exact: true })
    this.receivedButton = this.page.getByRole('button', { name: 'Received (1)', exact: true })
    this.openTheTrackerLink = this.page.getByRole('link', { name: 'Open the tracker →', exact: true })
    this.trackMyUpiPaymentsCheckbox = this.page.getByRole('checkbox', { name: 'Track my UPI payments', exact: true })
    this.addUpiIdButton = this.page.getByRole('button', { name: 'Add UPI ID', exact: true })
    this.makeLinkButton = this.page.getByRole('button', { name: 'Make link', exact: true })
    this.showTheTourWhenCheckbox = this.page.getByRole('checkbox', { name: 'Show the tour when I sign in', exact: true })
    this.startTourButton = this.page.getByRole('button', { name: 'Start tour', exact: true })
    this.turnOnButton = this.page.getByRole('button', { name: 'Turn on', exact: true })
    this.signOutOfAllButton = this.page.getByRole('button', { name: 'Sign out of all devices', exact: true })

    // Tables: a row by any text in it, and what is in a row (e.g. a row's Edit button)
    this.settingsTable = this.main.locator('table').nth(0) // 1 of 5 tables
    this.settingsRow = (text) => this.settingsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.settingsRowEditButton = (text) => this.settingsRow(text).getByRole('button', { name: /^Edit/ })
    this.settingsRowDeleteButton = (text) => this.settingsRow(text).getByRole('button', { name: /^Delete/ })
    this.settings2Table = this.main.locator('table').nth(1) // 2 of 5 tables
    this.settings2Row = (text) => this.settings2Table.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.settings2RowDeleteTransferButton = (text) => this.settings2Row(text).getByRole('button', { name: 'Delete transfer', exact: true })
    this.budgetsAndAlertsTable = this.main.locator('.card', { has: this.page.getByRole('heading', { name: 'Budgets & alerts', exact: true }) }).locator('table')
    this.budgetsAndAlertsRow = (text) => this.budgetsAndAlertsTable.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.budgetsAndAlertsRowEditBudgetButton = (text) => this.budgetsAndAlertsRow(text).getByRole('button', { name: 'Edit budget', exact: true })
    this.budgetsAndAlertsRowDeleteBudgetButton = (text) => this.budgetsAndAlertsRow(text).getByRole('button', { name: 'Delete budget', exact: true })
    this.settings3Table = this.main.locator('table').nth(3) // 4 of 5 tables
    this.settings3Row = (text) => this.settings3Table.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.settings3RowElementButton = (text) => this.settings3Row(text).locator('td').nth(3).locator('button')
    this.settings3RowRenameButton = (text) => this.settings3Row(text).getByRole('button', { name: /^Rename/ })
    this.settings3RowDeleteButton = (text) => this.settings3Row(text).getByRole('button', { name: /^Delete/ })
    this.settings4Table = this.main.locator('table').nth(4) // 5 of 5 tables
    this.settings4Row = (text) => this.settings4Table.locator('tbody tr', { hasText: text }) // the row that contains `text`
    this.settings4RowSetAliasButton = (text) => this.settings4Row(text).getByRole('button', { name: 'Set alias', exact: true })

    // Adding an account: after `getByRole('button', { name: 'Add account', exact: true })`
    this.addAccount = {
      nameInput: this.page.locator('div:has(> label:text-is("Name")) input'),
      bankInput: this.page.locator('div:has(> label:text-is("Bank")) input'),
      typeSelect: this.page.locator('div:has(> label:text-is("Type")) select'),
      lastInput: this.main.getByPlaceholder('Optional', { exact: true }).nth(1), // 2 of 2 alike
      balanceWhenAddedInput: this.page.locator('div:has(> label:text-is("Balance when added")) input[type=number]'),
      primaryCheckbox: this.page.getByLabel('Primary', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
    }

    // An account being edited: after `locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })`
    this.editAccount = {
      nameInput: this.page.locator('div:has(> label:text-is("Name")) input'),
      bankInput: this.page.locator('div:has(> label:text-is("Bank")) input'),
      typeSelect: this.page.locator('div:has(> label:text-is("Type")) select'),
      lastInput: this.main.getByPlaceholder('Optional', { exact: true }).nth(1), // 2 of 2 alike
      balanceWhenAddedInput: this.page.locator('div:has(> label:text-is("Balance when added")) input[type=number]'),
      primaryCheckbox: this.page.getByLabel('Primary', { exact: true }),
      closedCheckbox: this.page.getByLabel('Closed', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      saveAccountButton: this.page.getByRole('button', { name: 'Save account', exact: true }),
    }

    // A transfer between accounts: after `getByRole('button', { name: 'New transfer', exact: true })`
    this.newTransfer = {
      fromSelect: this.page.locator('div:has(> label:text-is("From")) select'),
      toSelect: this.page.locator('div:has(> label:text-is("To")) select'),
      amountInput: this.page.locator('div:has(> label:text-is("Amount")) input[type=number]'),
      dateInput: this.page.locator('div:has(> label:text-is("Date")) input'),
      openCalendarButton: this.page.getByRole('button', { name: 'Open calendar', exact: true }),
      noteInput: this.page.locator('div:has(> label:text-is("Note")) input'),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      recordTransferButton: this.page.getByRole('button', { name: 'Record transfer', exact: true }),
    }

    // Adding a budget: after `getByRole('button', { name: 'Add budget', exact: true })`
    this.addBudget = {
      budgetForSelect: this.page.locator('div:has(> label:text-is("Budget for")) select'),
      categoryInput: this.page.locator('div:has(> label:text-is("Category")) input'),
      monthlyLimitInput: this.page.locator('div:has(> label:text-is("Monthly limit")) input[type=number]'),
      activeCheckbox: this.page.getByLabel('Active', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
    }

    // The income categories: after `getByRole('tab', { name: 'Income (money received)', exact: true })`
    this.incomeCategories = {
      hideBankInterestButton: this.page.getByRole('button', { name: 'Hide Bank Interest', exact: true }),
      hideCashbackButton: this.page.getByRole('button', { name: 'Hide Cashback', exact: true }),
      hideDividendButton: this.page.getByRole('button', { name: 'Hide Dividend', exact: true }),
      hideMoneyReceivedButton: this.page.getByRole('button', { name: 'Hide Money received', exact: true }),
      hideRefundsButton: this.page.getByRole('button', { name: 'Hide Refunds', exact: true }),
      hideReimbursementButton: this.page.getByRole('button', { name: 'Hide Reimbursement', exact: true }),
      hideRentalButton: this.page.getByRole('button', { name: 'Hide Rental', exact: true }),
      hideSalaryButton: this.page.getByRole('button', { name: 'Hide Salary', exact: true }),
      hideSaleButton: this.page.getByRole('button', { name: 'Hide Sale', exact: true }),
    }

    // Adding an alias (pop-up): after `getByRole('button', { name: 'Add alias', exact: true })`
    this.addAlias = {
      closeButton: this.page.getByRole('button', { name: 'Close', exact: true }),
      whenATransactionHasInput: this.page.locator('div:has(> label:text-is("When a transaction has")) input'),
      showItAsInput: this.page.locator('div:has(> label:text-is("Show it as")) input'),
      categoryForMoneySentInput: this.page.locator('div:has(> label:text-is("Category for money sent (optional)")) input'),
      categoryForMoneyReceivedInput: this.page.locator('div:has(> label:text-is("Category for money received (optional)")) input'),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
      saveAliasButton: this.page.getByRole('button', { name: 'Save alias', exact: true }),
    }

    // Adding a UPI ID: after `getByRole('button', { name: 'Add UPI ID', exact: true })`
    this.addUpiId = {
      upiIdInput: this.page.locator('div:has(> label:text-is("UPI ID")) input'),
      linkedAccountSelect: this.page.locator('div:has(> label:text-is("Linked account")) select'),
      activeCheckbox: this.page.getByLabel('Active', { exact: true }),
      cancelButton: this.page.getByRole('button', { name: 'Cancel', exact: true }),
    }

    // No locator found for: addBudget: textbox "Alert at 90%"
    // </locators>
  }
}
