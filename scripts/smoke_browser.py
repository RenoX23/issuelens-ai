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
            page.get_by_role("textbox", name="Title").fill("The pods are failing")
            page.get_by_role("button", name="Analyze issue").click()
            expect(
                page.get_by_text("No documentation matches found.", exact=False)
            ).to_be_visible()
            expect(page.locator("#label")).to_have_text("bug")
            expect(page.locator("#evidence")).to_be_hidden()
            page.get_by_role("textbox", name="Title").fill(
                "Does a React Fragment add a wrapper node?"
            )
            page.get_by_role("textbox", name="Description").fill(
                "I am building a React component."
            )
            page.get_by_role("button", name="Analyze issue").click()
            expect(
                page.get_by_role("heading", name="Possible documentation matches")
            ).to_be_visible()
            expect(page.locator("#related a").first).to_be_visible()
            page.get_by_role("button", name="Switch to dark mode").click()
            if page.locator("html").get_attribute("data-theme") != "dark":
                raise AssertionError("Dark mode did not activate.")
            page.reload()
            if page.locator("html").get_attribute("data-theme") != "dark":
                raise AssertionError("The selected theme did not persist.")
            page.get_by_role("link", name="Classification evaluation").click()
            expect(
                page.get_by_role("heading", name="Classification evaluation")
            ).to_be_visible()
            expect(page.get_by_text("0.724", exact=True)).to_be_visible()
            page.get_by_label("Split").select_option("validation")
            expect(page.get_by_text("0.749", exact=True)).to_be_visible()
            if not page.evaluate("document.documentElement.scrollWidth <= innerWidth"):
                raise AssertionError("The workspace overflows the mobile viewport.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
