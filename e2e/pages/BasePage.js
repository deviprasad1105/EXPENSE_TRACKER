/** What every page object has: the Playwright page, and opening the page at its `static path`. */
export class BasePage {
  constructor(page) {
    this.page = page
  }

  /** Opens this page (the path is relative to `use.baseURL` in playwright.config.js) and waits for it to load. */
  async open() {
    await this.page.goto(this.constructor.path)
    await this.page.waitForLoadState('networkidle')
    return this
  }
}
