import http from 'http';
import fs from 'fs';
import path from 'path';
import { URL } from 'url';
import { 
  handleDataDeletionRequest, 
  deleteUserDataByFacebookId 
} from './lib/webhooks/data-deletion-callback';
import { logger } from './lib/utils/logger';

const PORT = 5000;
const PUBLIC_DIR = path.join(__dirname, 'public');

const MIME_TYPES: Record<string, string> = {
  '.html': 'text/html',
  '.css': 'text/css',
  '.js': 'application/javascript',
  '.json': 'application/json',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
};

function serveStaticFile(res: http.ServerResponse, filePath: string): void {
  const ext = path.extname(filePath);
  const contentType = MIME_TYPES[ext] || 'application/octet-stream';

  fs.readFile(filePath, (err, data) => {
    if (err) {
      res.writeHead(404, { 'Content-Type': 'text/html' });
      res.end('<h1>404 Not Found</h1>');
      return;
    }
    res.writeHead(200, { 
      'Content-Type': contentType,
      'Cache-Control': 'no-cache',
    });
    res.end(data);
  });
}

function parseBody(req: http.IncomingMessage): Promise<Record<string, string>> {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      try {
        const contentType = req.headers['content-type'] || '';
        if (contentType.includes('application/json')) {
          resolve(JSON.parse(body));
        } else if (contentType.includes('application/x-www-form-urlencoded')) {
          const params = new URLSearchParams(body);
          const result: Record<string, string> = {};
          params.forEach((value, key) => result[key] = value);
          resolve(result);
        } else {
          resolve({});
        }
      } catch {
        reject(new Error('Invalid body'));
      }
    });
    req.on('error', reject);
  });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url || '/', `http://localhost:${PORT}`);
  const pathname = url.pathname;

  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');

  if (req.method === 'POST' && (pathname === '/api/facebook/data-deletion' || pathname === '/api/data-deletion-callback')) {
    try {
      const body = await parseBody(req);
      const appSecret = process.env.META_APP_SECRET;

      if (!appSecret) {
        logger.error('META_APP_SECRET not configured');
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Server configuration error' }));
        return;
      }

      if (!body.signed_request) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Missing signed_request' }));
        return;
      }

      const baseUrl = process.env.APP_BASE_URL || `https://${req.headers.host}`;
      
      const response = await handleDataDeletionRequest(
        { signed_request: body.signed_request },
        appSecret,
        baseUrl,
        deleteUserDataByFacebookId
      );

      if (response) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify(response));
      } else {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Invalid request' }));
      }
    } catch (error) {
      logger.error('Data deletion callback error', { error });
      res.writeHead(500, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'Internal server error' }));
    }
    return;
  }

  if (pathname === '/deletion-status') {
    const code = url.searchParams.get('code');
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end(`
      <!DOCTYPE html>
      <html>
      <head><title>Deletion Status - Shothik AI</title></head>
      <body style="font-family: sans-serif; max-width: 600px; margin: 50px auto; padding: 20px;">
        <h1>Data Deletion Request</h1>
        <p>Your data deletion request has been processed.</p>
        <p><strong>Confirmation Code:</strong> ${code || 'N/A'}</p>
        <p>All your data has been permanently deleted from Shothik AI.</p>
      </body>
      </html>
    `);
    return;
  }

  if (req.method === 'GET') {
    let filePath = pathname === '/' 
      ? path.join(PUBLIC_DIR, 'privacy-policy.html')
      : path.join(PUBLIC_DIR, pathname);

    if (!filePath.includes('.')) {
      filePath += '.html';
    }

    if (fs.existsSync(filePath)) {
      serveStaticFile(res, filePath);
      return;
    }
  }

  res.writeHead(404, { 'Content-Type': 'text/html' });
  res.end('<h1>404 Not Found</h1>');
});

server.listen(PORT, '0.0.0.0', () => {
  logger.info(`Server running on http://0.0.0.0:${PORT}`);
  console.log(`Server running on http://0.0.0.0:${PORT}`);
  console.log('Available pages:');
  console.log(`  - http://localhost:${PORT}/privacy-policy`);
  console.log(`  - http://localhost:${PORT}/terms-of-service`);
  console.log(`  - http://localhost:${PORT}/data-deletion`);
  console.log('API endpoints:');
  console.log(`  - POST /api/facebook/data-deletion (primary)`);
  console.log(`  - POST /api/data-deletion-callback (legacy)`);
});
