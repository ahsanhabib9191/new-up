import { NextRequest, NextResponse } from 'next/server';
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.NEXTAUTH_SECRET || 'dev-secret-key-for-testing';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { email, password, name } = body;
    
    const userName = name || email?.split('@')[0] || 'Dev User';
    
    const token = jwt.sign(
      {
        id: 'dev-user-123',
        email: email || 'dev@example.com',
        name: userName,
      },
      JWT_SECRET,
      { expiresIn: '7d' }
    );
    
    return NextResponse.json({
      status: 'success',
      message: 'Registration successful',
      token: token,
      user: {
        _id: 'dev-user-123',
        id: 'dev-user-123',
        email: email || 'dev@example.com',
        name: userName,
        avatar: null,
        verified: false,
      }
    });
  } catch (error) {
    console.error('Register error:', error);
    return NextResponse.json(
      { status: 'error', message: 'Registration failed' },
      { status: 500 }
    );
  }
}
