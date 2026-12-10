"""Check the served workspace in Chromium."""

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    """Exercise the citation, abstention, and mobile layout in a real browser."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
            page.get_by_role("button", name="Load example").click()
            page.get_by_role("button", name="Analyze issue").click()
            expect(page.get_by_text("Documentation evidence found.")).to_be_visible()
            expect(page.locator("#label")).to_have_text("question")
            expect(page.locator("#source")).to_have_attribute(
                "href",
                "https://github.com/reactjs/react.dev/blob/3d9862bce9612a3aefb110d6e1f623e907e8bce2/src/content/reference/react/Fragment.md#L7",
            )
            page.get_by_role("textbox", name="Title").fill("DevTools crash on startup")
            page.get_by_role("button", name="Analyze issue").click()
            expect(page.get_by_text("Abstained.", exact=False)).to_be_visible()
            expect(page.locator("#label")).to_have_text("bug")
            expect(page.locator("#evidence")).to_be_hidden()
            if not page.evaluate("document.documentElement.scrollWidth <= innerWidth"):
                raise AssertionError("The workspace overflows the mobile viewport.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
