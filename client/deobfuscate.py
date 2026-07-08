"""
Client for download-forward-worker.

Usage:
    python deobfuscate.py <worker_base_url> <target_url> <filename> [<xor_key>] [--xor-bytes N]

Examples:
    # Download without obfuscation
    python deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip

    # Download with XOR obfuscation (key = "mysecret", header-only by default)
    python deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip mysecret

    # Download with custom XOR header size
    python deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip mysecret --xor-bytes 512
"""

import argparse
import base64
from urllib.request import Request, urlopen


def urlsafe_base64_encode(s: str) -> str:
    encoded = base64.urlsafe_b64encode(s.encode()).decode()
    return encoded.rstrip("=")


def xor_deobfuscate(data: bytes, key: str, header_bytes: int = 1024) -> bytes:
    key_bytes = key.encode()
    key_len = len(key_bytes)
    result = bytearray(data)
    limit = min(header_bytes, len(data))
    for i in range(limit):
        result[i] ^= key_bytes[i % key_len]
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(
        description="Download and optionally deobfuscate a file via download-forward-worker"
    )
    parser.add_argument("worker_base", help="Worker base URL (e.g. https://worker.example.com)")
    parser.add_argument("target_url", help="Target URL to download")
    parser.add_argument("filename", help="Output filename to save")
    parser.add_argument("xor_key", nargs="?", default="", help="XOR key (omit for no obfuscation)")
    parser.add_argument(
        "--xor-bytes",
        type=int,
        default=1024,
        help="Number of header bytes XOR'd by the worker (default: 1024)",
    )

    args = parser.parse_args()

    worker_base = args.worker_base.rstrip("/")
    target_url = args.target_url
    filename = args.filename
    xor_key = args.xor_key
    xor_bytes = args.xor_bytes

    encoded_url = urlsafe_base64_encode(target_url)
    query = f"forward={encoded_url}&name={filename}"
    if xor_key:
        query += f"&key={xor_key}"
    query += f"&xor_bytes={xor_bytes}"

    full_url = f"{worker_base}/?{query}"
    print(f"Fetching: {full_url}")

    req = Request(full_url, headers={"User-Agent": "DownloadForwardClient/1.0"})
    with urlopen(req) as resp:
        data = resp.read()

    if xor_key:
        data = xor_deobfuscate(data, xor_key, xor_bytes)
        print(f"Deobfuscated with key: {xor_key} (header bytes: {xor_bytes})")

    with open(filename, "wb") as f:
        f.write(data)

    print(f"Saved: {filename} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
