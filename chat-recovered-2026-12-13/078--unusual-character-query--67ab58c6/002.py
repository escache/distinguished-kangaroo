# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Unusual Character Query
# Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
# Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/020.py  SHA256: 4c4f7e2092cb5a29f6c810697b87df98a65ea0faadf2065b74a97ec1965020be
import requests
import os
import sys

# Base URLs for the urlscan API.
URLSCAN_SEARCH_URL = "https://urlscan.io/api/v1/search/?q=domain:"
URLSCAN_RESULT_URL = "https://urlscan.io/api/v1/result/"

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

def download_js_file(url, output_dir, filename):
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
    Iterates over its network requests and downloads those
    whose URL ends with .js or whose MIME type indicates JavaScript.
    """
    # The scan result JSON holds network requests in data.requests.
    requests_list = scan_result.get("data", {}).get("requests", [])
    js_count = 0
    for req in requests_list:
        url = req.get("url", "")
        mime = req.get("mime", "").lower()
        if url.endswith(".js") or "javascript" in mime:
            # Name the file using the scan's uuid and an index.
            uuid = scan_result.get("task", {}).get("uuid", "unknown")
            filename = f"{uuid}_js_{js_count}.js"
            download_js_file(url, output_dir, filename)
            js_count += 1
    return js_count

def main(domain, output_dir="js_files"):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    search_results = search_urlscan(domain)
    results = search_results.get("results", [])
    print(f"Found {len(results)} scan results for domain: {domain}")
    
    total_js = 0
    for res in results:
        uuid = res.get("task", {}).get("uuid", "")
        if not uuid:
            continue
        print(f"\nProcessing scan {uuid} ...")
        scan_result = get_scan_result(uuid)
        js_downloaded = process_scan_result(scan_result, output_dir)
        print(f"Downloaded {js_downloaded} JavaScript files from scan {uuid}")
        total_js += js_downloaded
    print(f"\nTotal JavaScript files downloaded: {total_js}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python download_js.py <domain> [output_directory]")
        sys.exit(1)
    domain = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "js_files"
    main(domain, output_dir)
