/**
 * Every page object, and what tools/capture-locators.js opens on it to capture its elements.
 *
 *   name, file, path   the page object, its file and the page's address
 *   who                signed in as 'user' / 'admin', or null (signed out)
 *   scope              'page' (default: inside <main>), 'shell' (menu, top bar, Add button) or 'modal' (a pop-up)
 *   open               clicks after loading `path` to reach the page (e.g. a split group from the list); states start
 *                      after them too
 *   states             parts that appear only after clicks (a tab, a panel, a pop-up), each captured into a group
 *                      of the page object: { name, about, steps: [clicks], within: 'main' | '.modal', rows }
 *
 * A click is Playwright code on `page`, e.g. "getByRole('tab', { name: 'Received', exact: true })".
 * `rows: true` also captures fields inside table rows (a row being edited in place).
 */
const tab = (name) => `getByRole('tab', { name: ${JSON.stringify(name).replace(/"/g, "'")}, exact: true })`
const button = (name) => `getByRole('button', { name: ${JSON.stringify(name).replace(/"/g, "'")}, exact: true })`
const firstRow = (action) => `locator('main tbody tr').first().getByRole('button', { name: /^${action}/ })`

export const PAGES = [
  { name: 'Login', file: 'pages/LoginPage.js', path: '/login', who: null, about: 'Sign in' },
  { name: 'Register', file: 'pages/RegisterPage.js', path: '/register', who: null, about: 'Create an account' },
  { name: 'ForgotPassword', file: 'pages/ForgotPasswordPage.js', path: '/forgot-password', who: null, about: 'Forgot password' },
  { name: 'RecoverAccount', file: 'pages/RecoverAccountPage.js', path: '/recover-account', who: null, about: 'Recover a deleted account' },
  {
    name: 'Dashboard', file: 'pages/DashboardPage.js', path: '/', who: 'user', about: 'Dashboard',
  },
  {
    name: 'DailyEntry', file: 'pages/DailyEntryPage.js', path: '/daily', who: 'user', about: 'Daily entry',
    states: [
      { name: 'manageItems', about: 'Your daily items (pop-up, its Manage items button)', steps: [button('Manage items')], within: '.modal' },
      {
        name: 'editItem', about: 'A daily item being edited (in the pop-up)', within: '.modal',
        steps: [button('Manage items'), "locator('.modal tbody tr').first().getByRole('button', { name: /^Edit/ })"],
      },
    ],
  },
  {
    name: 'Expenses', file: 'pages/ExpensesPage.js', path: '/expenses', who: 'user', about: 'Expenses: money sent and received',
    states: [
      { name: 'received', about: 'The Received tab', steps: [tab('Received')] },
      { name: 'editRow', about: 'A row being edited (its Edit button)', steps: [firstRow('Edit')], rows: true },
    ],
  },
  { name: 'Balance', file: 'pages/BalancePage.js', path: '/funds', who: 'user', about: 'Balance: money received' },
  {
    name: 'CreditCards', file: 'pages/CreditCardsPage.js', path: '/cards', who: 'user', about: 'Credit cards',
    states: [
      { name: 'pay', about: "Pay a card's bill (its Pay button)", steps: [button('Pay')] },
      { name: 'addBill', about: "Add a card's bill from its statement", steps: [button('Add bill')] },
      { name: 'reminders', about: "A card's reminders and limit", steps: [button('Reminders & limit')] },
    ],
  },
  { name: 'Reports', file: 'pages/ReportsPage.js', path: '/reports', who: 'user', about: 'Reports' },
  { name: 'Sharing', file: 'pages/SharingPage.js', path: '/sharing', who: 'user', about: 'Sharing' },
  {
    name: 'ImportRecords', file: 'pages/ImportRecordsPage.js', path: '/import', who: 'user', about: 'Import records: new import',
    states: [{ name: 'typeRecords', about: 'Typing records in instead of a file', steps: [button('Type records instead')] }],
  },
  { name: 'ImportHistory', file: 'pages/ImportHistoryPage.js', path: '/import/history', who: 'user', about: 'Import history' },
  { name: 'ImportPurge', file: 'pages/ImportPurgePage.js', path: '/import/purge', who: 'user', about: 'Purge records' },
  {
    name: 'Splits', file: 'pages/SplitsPage.js', path: '/splits', who: 'user', about: 'Split bills',
    states: [{ name: 'newGroup', about: 'Creating a group (pop-up)', steps: [button('New group')], within: '.modal' }],
  },
  {
    name: 'SplitGroup', file: 'pages/SplitGroupPage.js', path: '/splits', who: 'user', about: "A split group's page (open it from Split bills)",
    open: ["locator('main').getByRole('link').filter({ hasText: 'Test trip' }).first()"],
  },
  { name: 'UpiTracker', file: 'pages/UpiTrackerPage.js', path: '/upi', who: 'user', about: 'UPI tracker' },
  { name: 'AutoTracking', file: 'pages/AutoTrackingPage.js', path: '/auto-tracking', who: 'user', about: 'Auto tracking' },
  {
    name: 'Subscriptions', file: 'pages/SubscriptionsPage.js', path: '/subscriptions', who: 'user', about: 'Bills & subscriptions',
    states: [
      { name: 'addSubscription', about: 'Adding a subscription', steps: [button('Add subscription')] },
      { name: 'editSubscription', about: 'A subscription being edited', steps: [firstRow('Edit')], rows: true },
      { name: 'chargeHistory', about: "A subscription's charges", steps: [firstRow('Charge history')], rows: true },
      { name: 'bills', about: 'The Bills tab', steps: [tab('Bills')] },
    ],
  },
  {
    name: 'Investments', file: 'pages/InvestmentsPage.js', path: '/accounting/reports?r=investments', who: 'user', about: 'Investments',
    states: [
      { name: 'addInvestment', about: 'Adding an investment (pop-up)', steps: [button('Add investment')], within: '.modal' },
      { name: 'editHolding', about: 'A holding being edited (pop-up)', steps: [firstRow('Edit')], within: '.modal' },
      { name: 'addPayment', about: 'Adding a payment (a SIP…) to a holding (pop-up)', steps: [button('Add…')], within: '.modal' },
    ],
  },
  {
    name: 'Vouchers', file: 'pages/VouchersPage.js', path: '/accounting/vouchers', who: 'user', about: 'Accounting: vouchers',
    states: [{ name: 'newVoucher', about: 'A new voucher (pop-up)', steps: [button('New voucher')], within: '.modal' }],
  },
  {
    name: 'Ledgers', file: 'pages/LedgersPage.js', path: '/accounting/ledgers', who: 'user', about: 'Accounting: ledgers',
    states: [{ name: 'newLedger', about: 'A new ledger (pop-up)', steps: [button('New ledger')], within: '.modal' }],
  },
  {
    name: 'AccountingReports', file: 'pages/AccountingReportsPage.js', path: '/accounting/reports', who: 'user', about: 'Accounting: reports',
    states: ['Journal', 'General Ledger', 'Trading Account', 'Profit & Loss', 'Balance Sheet', 'Cash Flow'].map((r) => ({
      name: r.replace(/&/g, 'and').replace(/(?:^\w|\s+\w)/g, (m, i) => (i ? m.trim().toUpperCase() : m.toLowerCase())).replace(/\s+/g, ''),
      about: `The ${r} report`, steps: [tab(r)],
    })),
  },
  { name: 'BankReconciliation', file: 'pages/BankReconciliationPage.js', path: '/accounting/bank', who: 'user', about: 'Accounting: bank reconciliation' },
  {
    name: 'AccountingSettings', file: 'pages/AccountingSettingsPage.js', path: '/accounting/settings', who: 'user', about: 'Accounting: settings',
    states: [
      { name: 'postingRules', about: 'The Posting rules tab', steps: [button('Posting rules')], rows: true },
      { name: 'stock', about: 'The Stock tab', steps: [button('Stock')], rows: true },
    ],
  },
  { name: 'Notifications', file: 'pages/NotificationsPage.js', path: '/notifications', who: 'user', about: 'Notifications' },
  { name: 'Profile', file: 'pages/ProfilePage.js', path: '/profile', who: 'user', about: 'Profile' },
  {
    name: 'Settings', file: 'pages/SettingsPage.js', path: '/settings', who: 'user', about: 'Settings',
    states: [
      { name: 'addAccount', about: 'Adding an account', steps: [button('Add account')] },
      { name: 'editAccount', about: 'An account being edited', steps: ["locator('main tbody tr').first().getByRole('button', { name: /^Edit/ })"] },
      { name: 'newTransfer', about: 'A transfer between accounts', steps: [button('New transfer')] },
      { name: 'addBudget', about: 'Adding a budget', steps: [button('Add budget')] },
      { name: 'incomeCategories', about: 'The income categories', steps: [tab('Income (money received)')] },
      { name: 'addAlias', about: 'Adding an alias (pop-up)', steps: [button('Add alias')], within: '.modal' },
      { name: 'addUpiId', about: 'Adding a UPI ID', steps: [button('Add UPI ID')] },
    ],
  },
  {
    name: 'Admin', file: 'pages/AdminPage.js', path: '/admin', who: 'admin', about: 'Admin',
    states: ['Username requests', 'Deletion requests', 'Backups', 'Settings'].map((t) => ({
      name: t.split(' ').map((w, i) => (i ? w[0].toUpperCase() + w.slice(1) : w.toLowerCase())).join(''), about: `The ${t} tab`, steps: [button(t)],
    })),
  },
  // Parts of every signed-in page
  {
    name: 'AppShell', file: 'components/AppShell.js', path: '/', who: 'user', about: 'The menu, top bar and Add button around every signed-in page',
    scope: 'shell',
    states: [{ name: 'accountMenu', about: 'The account menu (the picture at the top right)', steps: ["locator('[data-tour=\"user-menu\"]')"], within: 'header' }],
  },
  {
    name: 'QuickAdd', file: 'components/QuickAddDialog.js', path: '/', who: 'user', about: 'Quick add (the Add button): one expense or money received',
    scope: 'modal', open: ["locator('.fab')"],
    states: [{ name: 'moneyIn', about: 'Money in', steps: ["getByRole('tab', { name: 'Money in' })"], within: '.modal' }],
  },
]
