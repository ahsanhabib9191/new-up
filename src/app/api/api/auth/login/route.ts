import { NextRequest, NextResponse } from 'next/server';
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.NEXTAUTH_SECRET || 'dev-secret-key-for-testing';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { email, password, auth_type, oneTapUser, googleToken } = body;
    
    const userEmail = email || oneTapUser?.email || 'dev@example.com';
    const userName = oneTapUser?.name || userEmail.split('@')[0] || 'Dev User';
    
    const token = jwt.sign(
      {
        id: 'dev-user-123',
        email: userEmail,
        name: userName,
      },
      JWT_SECRET,
      { expiresIn: '7d' }
    );
    
    return NextResponse.json({
      status: 'success',
      message: 'Login successful',
      token: token,
      user: {
        _id: 'dev-user-123',
        id: 'dev-user-123',
        email: userEmail,
        name: userName,
        avatar: null,
        verified: true,
      }
    });
  } catch (error) {
    console.error('Login error:', error);
    return NextResponse.json(
      { status: 'error', message: 'Login failed' },
      { status: 500 }
    );
  }
}
