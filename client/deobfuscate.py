"""
Client for download-forward-worker.

Usage:
    python deobfuscate.py <worker_base_url> <target_url> <filename> [<xor_key>]

Examples:
    # Download without obfuscation
    python deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip

    # Download with XOR obfuscation (key = "mysecret")
    python deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip mysecret
"""

import base64
import sys
from urllib.request import Request, urlopen


def urlsafe_base64_encode(s: str) -> str:
    """Encode string to URL-safe base64 without padding."""
    encoded = base64.urlsafe_b64encode(s.encode()).decode()
    return encoded.rstrip("=")


def xor_deobfuscate(data: bytes, key: str) -> bytes:
    """XOR each byte of data with the repeating key."""
    key_bytes = key.encode()
    key_len = len(key_bytes)
    return bytes(b ^ key_bytes[i % key_len] for i, b in enumerate(data))


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)

    worker_base = sys.argv[1].rstrip("/")
    target_url = sys.argv[2]
    filename = sys.argv[3]
    xor_key = sys.argv[4] if len(sys.argv) > 4 else ""

    encoded_url = urlsafe_base64_encode(target_url)
    query = f"forward={encoded_url}&name={filename}"
    if xor_key:
        query += f"&key={xor_key}"

    full_url = f"{worker_base}/?{query}"
    print(f"Fetching: {full_url}")

    req = Request(full_url, headers={"User-Agent": "DownloadForwardClient/1.0"})
    with urlopen(req) as resp:
        data = resp.read()

    if xor_key:
        data = xor_deobfuscate(data, xor_key)
        print(f"Deobfuscated with key: {xor_key}")

    with open(filename, "wb") as f:
        f.write(data)

    print(f"Saved: {filename} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
