# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Unusual Character Query
# Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
# Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/021.py  SHA256: 6b916df01b47da0faf96e5dd72f9604badd6ead576de275fb7a0a70673c67a3a
import requests
import os
import sys
from urllib.parse import urlsplit

# Base URLs for the urlscan API.
URLSCAN_SEARCH_URL = "https://urlscan.io/api/v1/search/?q=domain:"
URLSCAN_RESULT_URL = "https://urlscan.io/api/v1/result/"

# List of file extensions to download.
VALID_EXTENSIONS = (".js", ".json", ".config")
# Keywords to look for in the MIME type.
VALID_MIME_KEYWORDS = ["javascript", "json", "config"]

def search_urlscan(domain):
    """Search urlscan.io for a given domain."""
    response = requests.get(URLSCAN_SEARCH_URL + domain)
    response.raise_for_status()
    return response.json()

def get_scan_result(uuid):
    """Fetch the full scan result (detailed JSON) for a given scan UUID."""
    response = requests.get(URLSCAN_RESULT_URL + uuid + "/")
    response.raise_for_status()
    return response.json()

def download_file(url, output_dir, filename):
    """Downloads a file from url and writes it to output_dir/filename."""
    try:
        r = requests.get(url)
        r.raise_for_status()
        path = os.path.join(output_dir, filename)
        with open(path, "wb") as f:
            f.write(r.content)
        print(f"Downloaded {filename} from {url}")
    except Exception as e:
        print(f"Failed to download {url}: {e}")

def process_scan_result(scan_result, output_dir):
    """
    Process a scan result JSON.
    Iterates over its network requests and downloads those whose URL
    ends with a valid extension or whose MIME type indicates a desired file type.
    """
    requests_list = scan_result.get("data", {}).get("requests", [])
    file_count = 0
    for req in requests_list:
        url = req.get("url", "")
        mime = req.get("mime", "").lower()
        # Check if the URL ends with one of our valid extensions
        # or if the MIME type contains one of the keywords.
        if url.endswith(VALID_EXTENSIONS) or any(keyword in mime for keyword in VALID_MIME_KEYWORDS):
            # Use the scan's uuid to help name the file.
            uuid = scan_result.get("task", {}).get("uuid", "unknown")
            # Try to extract the file extension from the URL.
            ext = os.path.splitext(url)[1]
            if ext == "":
                ext = ".bin"
            filename = f"{uuid}_file_{file_count}{ext}"
            download_file(url, output_dir, filename)
            file_count += 1
    return file_count

def main(domain, output_dir="downloaded_files"):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    search_results = search_urlscan(domain)
    results = search_results.get("results", [])
    print(f"Found {len(results)} scan results for domain: {domain}")
    
    total_files = 0
    for res in results:
        uuid = res.get("task", {}).get("uuid", "")
        if not uuid:
            continue
        print(f"\nProcessing scan {uuid} ...")
        scan_result = get_scan_result(uuid)
        files_downloaded = process_scan_result(scan_result, output_dir)
        print(f"Downloaded {files_downloaded} files from scan {uuid}")
        total_files += files_downloaded
    print(f"\nTotal files downloaded: {total_files}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python download_js.py <domain> [output_directory]")
        sys.exit(1)
    domain = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "downloaded_files"
    main(domain, output_dir)
