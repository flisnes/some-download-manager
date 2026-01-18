from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from pathlib import Path


def get_download_links(page) -> list[str]:
    """
    Extract all download page links from an alphabet listing page.
    Returns list of hrefs like '/vault/49227'.
    """
    # Only get links from the main hovertable, not other parts of the page
    links = page.locator("table.hovertable tbody tr a[href^='/vault/']").all()
    return [link.get_attribute("href") for link in links]


def download_from_page(page, download_dir: Path, timeout_ms: int = 30000):
    """
    Click Download, handle optional Continue prompt, wait for download.
    Returns the path to the downloaded file.
    """
    download_path = None

    def handle_download(download):
        nonlocal download_path
        dest = download_dir / download.suggested_filename
        download.save_as(dest)
        download_path = dest

    page.on("download", handle_download)

    # Click the Download button
    page.click("#dl_form button[type='submit']")

    # Wait a moment to see if download starts or Continue button appears
    try:
        continue_btn = page.locator("button:has-text('Continue')")
        continue_btn.wait_for(state="visible", timeout=3000)
        continue_btn.click()
    except PlaywrightTimeout:
        # No Continue button appeared, download should already be starting
        pass

    # Wait for download to complete
    page.wait_for_timeout(timeout_ms)  # adjust based on file sizes

    if download_path and download_path.exists():
        return download_path
    raise Exception("Download did not complete")


def run_download_tests(base_url: str, letters: list[str], download_dir: str):
    download_path = Path(download_dir)
    download_path.mkdir(parents=True, exist_ok=True)

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        for letter in letters:
            listing_url = f"{base_url}/product/{letter}"
            print(f"Processing listing: {listing_url}")

            try:
                page.goto(listing_url, wait_until="networkidle")
                download_links = get_download_links(page)
                print(f"  Found {len(download_links)} download links")

                for link_href in download_links:
                    download_page_url = f"{base_url}{link_href}"
                    try:
                        page.goto(download_page_url, wait_until="networkidle")
                        file_path = download_from_page(page, download_path)
                        print(f"    ✓ Downloaded: {file_path.name}")
                        results.append({
                            "url": download_page_url,
                            "status": "success",
                            "file": str(file_path)
                        })
                    except Exception as e:
                        print(f"    ✗ Failed {link_href}: {e}")
                        results.append({
                            "url": download_page_url,
                            "status": "failed",
                            "error": str(e)
                        })

            except Exception as e:
                print(f"  ✗ Failed to load listing: {e}")
                results.append({
                    "url": listing_url,
                    "status": "failed",
                    "error": str(e)
                })

        browser.close()

    return results


if __name__ == "__main__":
    BASE_URL = "https://www.company.com"  # adjust this
    LETTERS = list("abcdefghijklmnopqrstuvwxyz")
    DOWNLOAD_DIR = "./downloads"

    results = run_download_tests(BASE_URL, LETTERS, DOWNLOAD_DIR)

    # Summary
    success = sum(1 for r in results if r["status"] == "success")
    failed = sum(1 for r in results if r["status"] == "failed")
    print(f"\nComplete: {success} succeeded, {failed} failed")
