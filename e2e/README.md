# End-to-end tests (Playwright)

Page objects hold the locators; test data comes from JSON (`data/`).

```
e2e/
  pages/            one page object per page: its locators, then (by hand) its actions
    registry.js     every page: path, who is signed in, and the tabs / panels / pop-ups to capture
    BasePage.js     open() at the page's path
  components/       parts of every signed-in page: AppShell (menu, top bar, Add button), QuickAddDialog
  data/seed.json    made-up records for the test account (accounts, a card, expenses, a fund, a group…)
  tests/            specs; fixtures.js gives `as('user' | 'admin' | null)`, a page signed in as that account
  tools/
    capture-locators.js   writes the locators into the page objects
    seed-test-data.js     loads data/seed.json into the test account
```

## What a page object has

```js
const expenses = new ExpensesPage(page)
await expenses.open()
await expenses.categorySelect.selectOption('Food')          // a field of the page
await expenses.expensesRowEditButton('Test lunch').click()       // a table row's button, by any text in the row
await expenses.received.…                                   // a group: what a tab / panel / pop-up shows (see the comment above it)
```

- **The page as it opens**: each field, button, link, tab bar and switch.
- **Tables**: `xTable`, `xRow(text)` (the row containing the text) and one function per thing in a row, e.g.
  `historyRowDeleteButton(text)`.
- **Groups** (`this.pay`, `this.editHolding`, …): the elements a tab, a panel or a pop-up adds, after the clicks
  written in the comment above each group (and in `pages/registry.js`).

## Setup

```
cd e2e
npm install
```

The tests use the installed Google Chrome (`E2E_CHANNEL=msedge` for Edge). Where and as whom to run come from the
environment, never from files:

| Variable | |
|---|---|
| `E2E_BASE_URL` | default `http://localhost:4321` (the local preview) |
| `E2E_USER`, `E2E_PASSWORD` | a **test account** with every feature on and no real data |
| `E2E_ADMIN_USER`, `E2E_ADMIN_PASSWORD` | optional: the Admin page |

Then give the test account its made-up records (safe to run again; it adds only what is missing):

```
npm run seed
```

## Run

```
npx playwright test                 # all tests
npx playwright test -g Expenses     # by name
npx playwright show-report          # the HTML report
```

`tests/locators.spec.js` checks every locator: each finds exactly one element, each row function finds the seed
rows, and each group is checked after the clicks that open it.

## When a page changes

```
npm run capture                     # every page
npm run capture -- Expenses         # only some
```

It rewrites only the block between `// <locators>` and `// </locators>` in each page object, so methods written
outside it stay. Locators are picked in this order: id or `data-tour`, label, role and name, placeholder, a label
next to the field, its column in a table row; then the part of the page it is in (menu, top bar, pop-up); last,
`.nth(i)` among look-alikes (marked `// i of n alike`). Texts with numbers match on the words before the number.
Elements named after a seed record ("Test …") are left to the row functions, so page objects don't depend on the
seed data. Capture with the test account only: what is captured is committed.

To capture a new tab, panel or pop-up, add it to the page's `states` in `pages/registry.js`.
