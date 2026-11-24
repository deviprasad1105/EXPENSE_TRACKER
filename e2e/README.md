# End-to-end tests (Playwright)

Page objects hold the locators; test data comes from JSON (`data/`, next step).

```
e2e/
  pages/            one page object per page: its locators, then (by hand) its actions
    registry.js     every page: name, file, path, who must be signed in
    BasePage.js     open() at the page's path
  components/       parts of every signed-in page: AppShell (menu, top bar, Add button), QuickAddDialog
  tests/            specs; fixtures.js gives `as('user' | 'admin' | null)`, a page signed in as that account
  tools/capture-locators.js   writes the locators into the page objects
```

## Setup

```
cd e2e
npm install
```

The tests use the installed Google Chrome (`E2E_CHANNEL=msedge` for Edge). They read where and as whom to run from the
environment. Never put passwords in files:

| Variable | |
|---|---|
| `E2E_BASE_URL` | default `http://localhost:4321` (the local preview) |
| `E2E_USER`, `E2E_PASSWORD` | a test account with every feature on and **no real data** |
| `E2E_ADMIN_USER`, `E2E_ADMIN_PASSWORD` | optional: the Admin page |

## Run

```
npx playwright test                 # all tests
npx playwright test -g Expenses     # by name
npx playwright show-report          # the HTML report
```

`tests/locators.spec.js` checks that every locator in every page object finds exactly one element on its page.

## When a page changes

```
npm run capture                     # every page
npm run capture -- Expenses         # only some
```

It rewrites only the block between `// <locators>` and `// </locators>` in each page object, so actions written
below it stay. Locators are picked in this order: id or `data-tour`, label, role and name, placeholder; a label
next to a field but not tied to it, then the menu/top bar/pop-up it is in; last, `.nth(i)` among look-alikes
(marked `// i of n alike`). Capture with an account that has no records: what is captured is committed.
