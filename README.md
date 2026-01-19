# Some Download Manager

Tool for testing file hosting through UI.

## Requirements

Install requirements

```bash
pip install -r requirements
```

Install chromium through playwright

```bash
python -m playwright install chromiu
```

## Usage

```
$ python file_downloader.py -h
usage: file_downloader.py [-h] [--paths PATHS] [--download-dir DOWNLOAD_DIR] [--headless] base_url

Download files from product pages

positional arguments:
  base_url              Base URL (e.g., https://www.company.com/product)

options:
  -h, --help            show this help message and exit
  --paths PATHS         Comma-separated path segments to iterate through (default: a-z)
  --download-dir DOWNLOAD_DIR
                        Directory to save downloads (default: ./downloads)
  --headless            Run browser in headless mode (no visible window)
```

Point it at your domain and use the `--paths` argument to specify which path segments the tool should look for download links.

Example:

```bash
python file_downloader.py https://company.com --paths "downloads,drivers,schematics"
```
