"""Optional end-to-end UI test. Run against a local server with a test database."""
import os
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("RENTIQ_TEST_BASE_URL", "http://127.0.0.1:8000")
EXECUTABLE = os.environ.get("RENTIQ_TEST_BROWSER")

with sync_playwright() as p:
    launch = {"headless": True}
    if EXECUTABLE:
        launch["executable_path"] = EXECUTABLE
    browser = p.chromium.launch(**launch)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    failures = []
    page.on("pageerror", lambda exc: failures.append(str(exc)))
    page.goto(BASE_URL, wait_until="networkidle")
    page.get_by_role("heading", name="Find a fair rent estimate.").wait_for()
    city = page.get_by_role("combobox", name="City", exact=True)
    locality = page.get_by_role("combobox", name="Locality", exact=True)
    before = locality.locator("option").all_text_contents()
    city.select_option("Bangalore")
    after = locality.locator("option").all_text_contents()
    assert before != after and after
    city.select_option("Mumbai")
    locality.select_option("Bandra West")
    with page.expect_response(lambda r: r.url.endswith("/api/predict") and r.request.method == "POST") as response:
        page.get_by_role("button", name="Estimate monthly rent").click()
    output = response.value.json()
    assert response.value.status == 201 and output["estimated_rent"] > 0
    page.get_by_text("Prediction saved", exact=True).wait_for()
    assert "₹" in page.locator(".result-value").inner_text()
    page.get_by_role("button", name="Market insights").click()
    page.get_by_role("heading", name="Understand the rental dataset.").wait_for()
    page.get_by_role("button", name="Model performance").click()
    page.get_by_role("heading", name="Transparent model evaluation.").wait_for()
    page.get_by_role("button", name="Prediction history").click()
    page.get_by_role("heading", name="Review your saved estimates.").wait_for()
    with page.expect_download() as download:
        page.get_by_role("link", name="Export CSV").click()
    assert download.value.suggested_filename == "rentiq-history.csv"
    page.get_by_role("textbox", name="Search current history page").fill("doesnotexist")
    page.get_by_text("No matching records").wait_for()
    page.get_by_role("textbox", name="Search current history page").fill("")
    page.on("dialog", lambda dialog: dialog.accept())
    delete = page.get_by_role("button", name=f"Delete prediction {output['id']}")
    delete.click()
    delete.wait_for(state="detached")
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="Open navigation").click()
    page.get_by_role("button", name="Rent estimator").click()
    page.get_by_role("heading", name="Find a fair rent estimate.").wait_for()
    assert page.locator(".result-value").inner_text() == "—"
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not failures, failures
    browser.close()
    print("Desktop and mobile workflows passed.")
