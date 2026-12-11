"""Exercise the served workspace in installed Chrome."""

import os

from playwright.sync_api import Page, expect, sync_playwright


def open_view(page: Page, name: str) -> None:
    """Follow the same navigation a visitor sees at this viewport."""
    menu = page.get_by_role("button", name="Menu", exact=True)
    if menu.is_visible():
        menu.click()
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()


def check_intake(page: Page) -> None:
    """Check linked evidence, stale result clearing, matches and abstention."""
    for case, title, message in (
        ("fragment", "React Fragment", "Documentation evidence found."),
        ("effect", "useEffect", "Possible matches found."),
        ("pods", "pods", "No documentation matches found."),
    ):
        page.get_by_label("Try a case").select_option(case)
        page.get_by_role("button", name="Load example").click()
        assert title in page.get_by_label("Issue title").input_value()
        expect(page.locator("#assessment")).to_be_hidden()
        page.get_by_role("button", name="Analyze issue").click()
        expect(page.get_by_role("status")).to_contain_text(message)
        if case == "fragment":
            expect(page.locator("#label")).to_have_text("question")
            expect(page.locator("#source")).to_have_attribute(
                "href",
                "https://github.com/reactjs/react.dev/blob/3d9862bce9612a3aefb110d6e1f623e907e8bce2/src/content/reference/react/Fragment.md#L7",
            )
        elif case == "effect":
            expect(page.locator("#related a").first).to_be_visible()
        else:
            expect(page.locator("#label")).to_have_text("bug")
            expect(page.locator("#related-section")).to_be_hidden()
            expect(page.locator("#evidence")).to_be_hidden()
    page.get_by_label("Issue title").fill("An edited issue")
    expect(page.locator("#assessment")).to_be_hidden()


def check_layout(page: Page) -> None:
    """Check every view at phone, tablet and desktop widths in both themes."""
    for width in (375, 768, 1280):
        page.set_viewport_size({"width": width, "height": 880})
        for theme in ("light", "dark"):
            if page.locator("html").get_attribute("data-theme") != theme:
                page.get_by_role("button", name=f"Switch to {theme} mode").click()
            for name in (
                "Issue triage",
                "Classification evaluation",
                "Retrieval evaluation",
                "Cases & limits",
            ):
                open_view(page, name)
                expect(page.locator(".page:visible h1")).to_be_visible()
                if not page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ):
                    raise AssertionError(f"Overflow at {width}px in {name} ({theme}).")


def main() -> None:
    """Check application behavior and rendering without a hosted model."""
    base_url = os.environ.get("ISSUELENS_SMOKE_URL", "http://127.0.0.1:8000")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(
                viewport={"width": 375, "height": 844}, color_scheme="light"
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "console",
                lambda message: (
                    errors.append(message.text) if message.type == "error" else None
                ),
            )
            page.goto(base_url, wait_until="networkidle")
            assert page.evaluate("document.fonts.check('16px Manrope')")
            check_intake(page)
            page.get_by_role("button", name="Switch to dark mode").click()
            page.reload()
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            open_view(page, "Classification evaluation")
            expect(page.get_by_text("0.724", exact=True)).to_be_visible()
            page.get_by_label("Split", exact=True).select_option("validation")
            expect(page.get_by_text("0.749", exact=True)).to_be_visible()
            page.get_by_label("Measure").select_option("bug")
            expect(page.get_by_text("0.735", exact=True)).to_be_visible()
            expect(page.locator("progress")).to_have_count(3)
            open_view(page, "Retrieval evaluation")
            page.get_by_text("Inspect a BM25 miss").click()
            expect(page.get_by_text("For issue #8561", exact=False)).to_be_visible()
            open_view(page, "Cases & limits")
            page.get_by_role("button", name="Try case").last.click()
            expect(page.get_by_label("Issue title")).to_have_value(
                "The pods are failing"
            )
            check_layout(page)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
