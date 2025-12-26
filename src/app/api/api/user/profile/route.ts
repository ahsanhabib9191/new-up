import { NextRequest, NextResponse } from 'next/server';
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.NEXTAUTH_SECRET || 'dev-secret-key-for-testing';
const IS_DEV = process.env.NODE_ENV === 'development' || process.env.NEXT_PUBLIC_DEV_AUTO_LOGIN === 'true';

const DEV_USER = {
  _id: 'dev-user-123',
  id: 'dev-user-123',
  email: process.env.NEXT_PUBLIC_DEV_EMAIL || 'dev@example.com',
  name: 'Dev User',
  avatar: null,
  verified: true,
  subscription: {
    plan: 'pro',
    status: 'active'
  },
  permissions: ['marketing', 'agents', 'writing-studio'],
  createdAt: new Date().toISOString(),
};

export async function GET(request: NextRequest) {
  try {
    const authHeader = request.headers.get('authorization');
    
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      return NextResponse.json(
        { status: 'error', message: 'No token provided' },
        { status: 401 }
      );
    }
    
    const token = authHeader.substring(7);
    
    if (IS_DEV && token.startsWith('dev-token-')) {
      return NextResponse.json(DEV_USER);
    }
    
    try {
      const decoded = jwt.verify(token, JWT_SECRET) as any;
      
      return NextResponse.json({
        _id: decoded.id || 'dev-user-123',
        id: decoded.id || 'dev-user-123',
        email: decoded.email || 'dev@example.com',
        name: decoded.name || 'Dev User',
        avatar: null,
        verified: true,
        subscription: {
          plan: 'pro',
          status: 'active'
        },
        permissions: ['marketing', 'agents', 'writing-studio'],
        createdAt: new Date().toISOString(),
      });
    } catch (jwtError) {
      if (IS_DEV) {
        return NextResponse.json(DEV_USER);
      }
      return NextResponse.json(
        { status: 'error', message: 'Invalid token' },
        { status: 401 }
      );
    }
  } catch (error) {
    console.error('Get profile error:', error);
    return NextResponse.json(
      { status: 'error', message: 'Failed to get profile' },
      { status: 500 }
    );
  }
}
