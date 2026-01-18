from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from pathlib import Path
from urllib.parse import urljoin
import argparse
import time


def dismiss_cookie_popups(page):
    """Dismiss cookie/consent popups if they appear."""
    # List of consent button selectors to try
    consent_buttons = [
        "button:has-text('AGREE')",
        "button:has-text('Consent')",
    ]

    for selector in consent_buttons:
        try:
            btn = page.locator(selector)
            btn.wait_for(state="visible", timeout=3000)
            btn.click()
            page.wait_for_timeout(500)  # Brief wait for popup to close
            print(f"  Dismissed consent popup ({selector})")
        except PlaywrightTimeout:
            pass  # This popup didn't appear


def get_download_links(page) -> list[str]:
    """
    Extract all download page links from an alphabet listing page.
    Returns list of hrefs like '/vault/49227'.
    """
    # Only get links from the main content table (table.rounded inside main.mainContent)
    # This avoids picking up /vault/ links from sidebars or other page sections
    links = page.locator("main.mainContent table.rounded tbody tr td a[href^='/vault/']").all()
    hrefs = [link.get_attribute("href") for link in links]
    # Filter out rating/metadata links
    return [href for href in hrefs if "rating" not in href]


def download_from_page(page, download_dir: Path, timeout_sec: int = 120):
    """
    Click Download, handle optional Continue prompt, wait for download to complete.
    Returns the path to the downloaded file.
    """
    download_started = []

    def handle_download(download):
        download_started.append(download)

    # Register download handler before clicking anything
    page.on("download", handle_download)

    # Click the Download button
    page.locator("#dl_form button[type='submit']").click()

    # Handle optional Continue button
    try:
        continue_btn = page.locator("button:has-text('Continue')")
        continue_btn.wait_for(state="visible", timeout=5000)
        continue_btn.click()
    except PlaywrightTimeout:
        pass  # No Continue button appeared

    # Wait for download to start
    start_time = time.time()
    while not download_started and (time.time() - start_time) < timeout_sec:
        page.wait_for_timeout(500)

    if not download_started:
        raise Exception("Download did not start")

    download = download_started[0]

    # Wait for download to complete (path() blocks until finished)
    download.path()

    # Save to our download directory
    dest = download_dir / download.suggested_filename
    download.save_as(dest)

    # Clean up the event listener
    page.remove_listener("download", handle_download)

    if dest.exists():
        return dest
    raise Exception("Download did not complete")


def run_download_tests(base_url: str, letters: list[str], download_dir: str):
    download_path = Path(download_dir)
    download_path.mkdir(parents=True, exist_ok=True)

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # Set to True for nightly runs
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        first_page = True
        for letter in letters:
            listing_url = f"{base_url}/{letter}"
            print(f"Processing listing: {listing_url}")

            try:
                page.goto(listing_url, wait_until="domcontentloaded")
                if first_page:
                    dismiss_cookie_popups(page)
                    first_page = False
                download_links = get_download_links(page)
                print(f"  Found {len(download_links)} download links")

                for link_href in download_links:
                    # urljoin handles absolute paths like /vault/123 correctly
                    download_page_url = urljoin(base_url, link_href)
                    try:
                        page.goto(download_page_url, wait_until="domcontentloaded")
                        file_path = download_from_page(page, download_path)
                        print(f"    Downloaded: {file_path.name}")
                        results.append({
                            "url": download_page_url,
                            "status": "success",
                            "file": str(file_path)
                        })
                    except Exception as e:
                        print(f"    Failed {link_href}: {e}")
                        results.append({
                            "url": download_page_url,
                            "status": "failed",
                            "error": str(e)
                        })

            except Exception as e:
                print(f"  Failed to load listing: {e}")
                results.append({
                    "url": listing_url,
                    "status": "failed",
                    "error": str(e)
                })

        browser.close()

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download files from product pages")
    parser.add_argument("base_url", help="Base URL (e.g., https://www.company.com/product)")
    parser.add_argument("--letters", default="abcdefghijklmnopqrstuvwxyz",
                        help="Letters to iterate through (default: a-z)")
    parser.add_argument("--download-dir", default="./downloads",
                        help="Directory to save downloads (default: ./downloads)")
    args = parser.parse_args()

    results = run_download_tests(args.base_url, list(args.letters), args.download_dir)

    # Summary
    success = sum(1 for r in results if r["status"] == "success")
    failed = sum(1 for r in results if r["status"] == "failed")
    print(f"\nComplete: {success} succeeded, {failed} failed")
