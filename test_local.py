"""
Local end-to-end test for download-forward-worker.

Prerequisites:
    - Worker running at http://localhost:8787 (via `npx wrangler dev`)
    - Python 3.6+

Usage:
    python test_local.py

What it does:
    1. Starts a temporary HTTP server on port 8765 serving test-files/
    2. Encodes a test URL as URL-safe base64
    3. Requests the worker without obfuscation -> verifies content
    4. Requests the worker with XOR obfuscation -> deobfuscates -> verifies content
    5. Requests with a large file (> header size) -> deobfuscates -> verifies
    6. Shuts down the temp server
"""

import base64
import os
import subprocess
import sys
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.request import Request, urlopen

HEADER_XOR_SIZE = 1024
LARGE_FILE_SIZE = 2000


def urlsafe_base64_encode(s: str) -> str:
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def xor_deobfuscate(data: bytes, key: str, header_bytes: int = HEADER_XOR_SIZE) -> bytes:
    key_bytes = key.encode()
    key_len = len(key_bytes)
    result = bytearray(data)
    limit = min(header_bytes, len(data))
    for i in range(limit):
        result[i] ^= key_bytes[i % key_len]
    return bytes(result)


def start_file_server(port: int, directory: str):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=directory, **kwargs)

        def log_message(self, fmt, *args):
            print(f"  [file-server] {args[0]} {args[1]} {args[2]}")

    server = HTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"  [file-server] http://127.0.0.1:{port}/")
    return server


def test_no_obfuscation(worker_url: str, file_url: str, filename: str):
    encoded = urlsafe_base64_encode(file_url)
    full_url = f"{worker_url}/?forward={encoded}&name={filename}"

    print(f"\n--- Test 1: Download without obfuscation ---")
    print(f"  GET {full_url}")

    req = Request(full_url)
    with urlopen(req) as resp:
        data = resp.read()

    content = data.decode("utf-8")
    print(f"  Status: {resp.status}")
    print(f"  Content-Disposition: {resp.headers.get('Content-Disposition')}")
    print(f"  Content: {content}")

    assert "Hello from download-forward-worker" in content, "Content mismatch!"
    print("  ✅ PASS: Content verified")
    return True


def test_with_obfuscation(worker_url: str, file_url: str, filename: str, key: str):
    encoded = urlsafe_base64_encode(file_url)
    full_url = f"{worker_url}/?forward={encoded}&name={filename}&key={key}"

    print(f"\n--- Test 2: Download with XOR obfuscation (key='{key}') ---")
    print(f"  GET {full_url}")

    req = Request(full_url)
    with urlopen(req) as resp:
        obfuscated = resp.read()

    print(f"  Status: {resp.status}")
    print(f"  Obfuscated bytes (first 20): {list(obfuscated[:20])}")

    original = "Hello from download-forward-worker! this is a test file.".encode("utf-8")
    if len(obfuscated) >= len(original):
        different = any(
            obfuscated[i] != original[i] for i in range(len(original))
        )
        print(f"  Bytes differ from original: {different}")

    deobfuscated = xor_deobfuscate(obfuscated, key)
    content = deobfuscated.decode("utf-8")
    print(f"  Deobfuscated: {content}")

    assert "Hello from download-forward-worker" in content, "Deobfuscation failed!"
    print("  ✅ PASS: Deobfuscation verified")
    return True


def test_large_file_obfuscation(worker_url: str, file_url: str, filename: str, key: str):
    encoded = urlsafe_base64_encode(file_url)
    full_url = f"{worker_url}/?forward={encoded}&name={filename}&key={key}&xor_bytes={HEADER_XOR_SIZE}"

    print(f"\n--- Test 3: Large file (> header size) with XOR ---")
    print(f"  GET {full_url}")

    req = Request(full_url)
    with urlopen(req) as resp:
        obfuscated = resp.read()

    assert len(obfuscated) == LARGE_FILE_SIZE, f"Size mismatch: {len(obfuscated)} vs {LARGE_FILE_SIZE}"

    deobfuscated = xor_deobfuscate(obfuscated, key)

    expected = bytearray(LARGE_FILE_SIZE)
    for i in range(LARGE_FILE_SIZE):
        expected[i] = i % 256

    assert bytes(deobfuscated) == bytes(expected), "Large file deobfuscation mismatch!"
    print("  ✅ PASS: Large file roundtrip verified")

    untouched = True
    for i in range(HEADER_XOR_SIZE, LARGE_FILE_SIZE):
        if obfuscated[i] != expected[i]:
            untouched = False
            print(f"  ⚠ Byte {i} was XOR'd but should not have been")
            break
    if untouched:
        print(f"  ✅ PASS: Bytes after header ({HEADER_XOR_SIZE}+) are untouched on wire")

    return True


def create_large_test_file(directory: str, filename: str):
    filepath = Path(directory) / filename
    content = bytearray(LARGE_FILE_SIZE)
    for i in range(LARGE_FILE_SIZE):
        content[i] = i % 256
    filepath.write_bytes(bytes(content))
    return filepath


def main():
    WORKER_PORT = 8787
    FILE_PORT = 8765
    PROJECT_ROOT = Path(__file__).resolve().parent
    TEST_DIR = PROJECT_ROOT / "test-files"
    SMALL_FILE = "hello.txt"
    LARGE_FILE = "_test_large.bin"
    XOR_KEY = "testkey123"

    worker_url = f"http://127.0.0.1:{WORKER_PORT}"
    file_server = start_file_server(FILE_PORT, str(TEST_DIR))
    time.sleep(0.5)

    large_file_path = create_large_test_file(TEST_DIR, LARGE_FILE)
    large_file_url = f"http://127.0.0.1:{FILE_PORT}/{LARGE_FILE}"

    try:
        test_no_obfuscation(worker_url, f"http://127.0.0.1:{FILE_PORT}/{SMALL_FILE}", SMALL_FILE)
        test_with_obfuscation(worker_url, f"http://127.0.0.1:{FILE_PORT}/{SMALL_FILE}", SMALL_FILE, XOR_KEY)
        test_large_file_obfuscation(worker_url, large_file_url, LARGE_FILE, XOR_KEY)
        print("\n🎉 All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    finally:
        large_file_path.unlink(missing_ok=True)
        file_server.shutdown()


if __name__ == "__main__":
    main()
