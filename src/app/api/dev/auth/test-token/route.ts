import { NextRequest, NextResponse } from 'next/server';
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.JWT_SECRET || process.env.NEXTAUTH_SECRET || 'dev-secret-key';
const isDevelopment = process.env.NODE_ENV === 'development';
const DEV_AUTH_ENABLED = process.env.DEV_AUTH_ENABLED === 'true' || isDevelopment;

interface TestTokenRequest {
  email?: string;
  _id?: string;
  package?: string;
  role?: string;
  is_verified?: boolean;
  expiresIn?: string;
}

export async function POST(request: NextRequest) {
  if (!isDevelopment) {
    return NextResponse.json(
      { error: 'This endpoint is only available in development mode' },
      { status: 403 }
    );
  }

  if (!DEV_AUTH_ENABLED) {
    return NextResponse.json(
      { error: 'Dev auth is disabled. Set DEV_AUTH_ENABLED=true to enable.' },
      { status: 403 }
    );
  }

  console.warn('[DEV AUTH] Generating test JWT - THIS ENDPOINT IS DEV-ONLY');

  let body: TestTokenRequest = {};
  try {
    body = await request.json();
  } catch {
    body = {};
  }

  const user = {
    _id: body._id || 'dev-user-' + crypto.randomUUID().slice(0, 8),
    email: body.email || 'dev@example.com',
    name: 'Dev User',
    package: body.package || 'free',
    is_verified: body.is_verified ?? true,
    role: body.role || 'user',
  };

  const expiresInValue = body.expiresIn || '24h';

  const token = jwt.sign(user, JWT_SECRET, { expiresIn: expiresInValue } as jwt.SignOptions);

  return NextResponse.json({
    token,
    expiresIn: expiresInValue,
    user,
    warning: 'This token is for development testing only. Never use in production.',
  });
}

export async function GET() {
  if (!isDevelopment) {
    return NextResponse.json(
      { error: 'This endpoint is only available in development mode' },
      { status: 403 }
    );
  }

  return NextResponse.json({
    endpoint: '/api/dev/auth/test-token',
    method: 'POST',
    description: 'Generate a test JWT for local development',
    body: {
      email: 'string (optional, default: dev@example.com)',
      _id: 'string (optional, auto-generated)',
      package: 'string (optional, default: free)',
      role: 'string (optional, default: user)',
      is_verified: 'boolean (optional, default: true)',
      expiresIn: 'string (optional, default: 24h)',
    },
    example: {
      email: 'test@example.com',
      package: 'pro',
    },
    warning: 'DEV-ONLY: This endpoint is disabled in production builds.',
  });
}
