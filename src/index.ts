const DEFAULT_XOR_BYTES = 1024;

function urlSafeBase64Decode(encoded: string): string {
  let str = encoded.replace(/-/g, '+').replace(/_/g, '/');
  while (str.length % 4 !== 0) {
    str += '=';
  }
  return atob(str);
}

export default {
  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);

    if (request.method === 'OPTIONS') {
      return new Response(null, {
        headers: {
          'Access-Control-Allow-Origin': '*',
          'Access-Control-Allow-Methods': 'GET, OPTIONS',
          'Access-Control-Max-Age': '86400',
        },
      });
    }

    if (request.method !== 'GET') {
      return new Response('Method Not Allowed', { status: 405 });
    }

    const forward = url.searchParams.get('forward');
    const fileName = url.searchParams.get('name');
    const key = url.searchParams.get('key');
    const xorBytesParam = url.searchParams.get('xor_bytes');
    const xorBytes = xorBytesParam !== null ? parseInt(xorBytesParam, 10) : DEFAULT_XOR_BYTES;

    if (!forward || !fileName) {
      return new Response('Missing "forward" or "name" parameter', { status: 400 });
    }

    if (xorBytesParam !== null && (isNaN(xorBytes) || xorBytes < 0)) {
      return new Response('Invalid "xor_bytes" parameter', { status: 400 });
    }

    let targetUrl: string;
    try {
      targetUrl = urlSafeBase64Decode(forward);
    } catch {
      return new Response('Invalid base64 encoding in "forward" parameter', { status: 400 });
    }

    let response: Response;
    try {
      response = await fetch(targetUrl, {
        redirect: 'follow',
        headers: { 'User-Agent': 'DownloadForwardWorker/1.0' },
      });
    } catch {
      return new Response('Failed to fetch target URL', { status: 502 });
    }

    if (!response.ok) {
      return new Response(`Upstream returned ${response.status}`, { status: 502 });
    }

    const responseHeaders = new Headers();
    responseHeaders.set('Access-Control-Allow-Origin', '*');
    responseHeaders.set(
      'Content-Disposition',
      `attachment; filename="${encodeURIComponent(fileName)}"`,
    );

    const upstreamType = response.headers.get('Content-Type');
    if (upstreamType) {
      responseHeaders.set('Content-Type', upstreamType);
    } else {
      responseHeaders.set('Content-Type', 'application/octet-stream');
    }

    const contentLength = response.headers.get('Content-Length');
    if (contentLength) {
      responseHeaders.set('Content-Length', contentLength);
    }

    if (key && xorBytes > 0) {
      const buf = await response.arrayBuffer();
      const keyBytes = new TextEncoder().encode(key);
      const view = new Uint8Array(buf);
      const n = Math.min(xorBytes, view.length);
      for (let i = 0; i < n; i++) {
        view[i] ^= keyBytes[i % keyBytes.length];
      }
      return new Response(buf, {
        status: 200,
        headers: responseHeaders,
      });
    }

    return new Response(response.body, {
      status: 200,
      headers: responseHeaders,
    });
  },
};
