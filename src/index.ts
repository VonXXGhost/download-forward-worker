const DEFAULT_XOR_BYTES = 1024;

function urlSafeBase64Decode(encoded: string): string {
  let str = encoded.replace(/-/g, '+').replace(/_/g, '/');
  while (str.length % 4 !== 0) {
    str += '=';
  }
  return atob(str);
}

function xorTransform(key: string, headerBytes: number): TransformStream<Uint8Array, Uint8Array> {
  const keyBytes = new TextEncoder().encode(key);
  let bytesProcessed = 0;
  return new TransformStream({
    transform(chunk, controller) {
      if (bytesProcessed >= headerBytes) {
        controller.enqueue(chunk);
        return;
      }

      const result = new Uint8Array(chunk.length);
      const remaining = headerBytes - bytesProcessed;
      const xorLen = Math.min(remaining, chunk.length);

      for (let i = 0; i < xorLen; i++) {
        result[i] = chunk[i] ^ keyBytes[(bytesProcessed + i) % keyBytes.length];
      }
      for (let i = xorLen; i < chunk.length; i++) {
        result[i] = chunk[i];
      }

      bytesProcessed += chunk.length;
      controller.enqueue(result);
    },
  });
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

    let body: ReadableStream<Uint8Array> | null = response.body;

    if (key && body && xorBytes > 0) {
      body = body.pipeThrough(xorTransform(key, xorBytes));
    }

    return new Response(body, {
      status: 200,
      headers: responseHeaders,
    });
  },
};
