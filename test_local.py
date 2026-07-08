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
    5. Shuts down the temp server
"""

import base64
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.request import Request, urlopen


def urlsafe_base64_encode(s: str) -> str:
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def xor_deobfuscate(data: bytes, key: str) -> bytes:
    key_bytes = key.encode()
    return bytes(b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(data))


def start_file_server(port: int, directory: str):
    """Start a simple HTTP file server in the background."""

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
    """Test download without obfuscation."""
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
    """Test download with XOR obfuscation."""
    encoded = urlsafe_base64_encode(file_url)
    full_url = f"{worker_url}/?forward={encoded}&name={filename}&key={key}"

    print(f"\n--- Test 2: Download with XOR obfuscation (key='{key}') ---")
    print(f"  GET {full_url}")

    req = Request(full_url)
    with urlopen(req) as resp:
        obfuscated = resp.read()

    print(f"  Status: {resp.status}")
    print(f"  Obfuscated bytes (first 20): {list(obfuscated[:20])}")

    # Verify it's different from original
    original = "Hello from download-forward-worker! this is a test file.".encode("utf-8")
    if len(obfuscated) >= len(original):
        different = any(
            obfuscated[i] != original[i] for i in range(len(original))
        )
        print(f"  Bytes differ from original: {different}")

    # Deobfuscate
    deobfuscated = xor_deobfuscate(obfuscated, key)
    content = deobfuscated.decode("utf-8")
    print(f"  Deobfuscated: {content}")

    assert "Hello from download-forward-worker" in content, "Deobfuscation failed!"
    print("  ✅ PASS: Deobfuscation verified")
    return True


def main():
    WORKER_PORT = 8787
    FILE_PORT = 8765
    PROJECT_ROOT = Path(__file__).resolve().parent
    TEST_DIR = PROJECT_ROOT / "test-files"
    FILENAME = "hello.txt"
    XOR_KEY = "testkey123"

    worker_url = f"http://127.0.0.1:{WORKER_PORT}"
    file_url = f"http://127.0.0.1:{FILE_PORT}/{FILENAME}"

    # 1. Start file server (or check if already running)
    file_server = start_file_server(FILE_PORT, str(TEST_DIR))
    time.sleep(0.5)

    try:
        # 2. Test without obfuscation
        test_no_obfuscation(worker_url, file_url, FILENAME)

        # 3. Test with obfuscation
        test_with_obfuscation(worker_url, file_url, FILENAME, XOR_KEY)

        print("\n🎉 All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    finally:
        file_server.shutdown()


if __name__ == "__main__":
    main()
