import { NextRequest, NextResponse } from 'next/server';
import crypto from 'crypto';

export async function GET(request: NextRequest) {
  try {
    const privateKey = process.env.IMAGEKIT_PRIVATE_KEY || '';
    const publicKey = process.env.IMAGEKIT_PUBLIC_KEY || '';
    
    if (!privateKey || !publicKey) {
      return NextResponse.json({
        success: true,
        data: {
          token: '',
          expire: 0,
          signature: '',
          message: 'ImageKit not configured - set IMAGEKIT_PRIVATE_KEY and IMAGEKIT_PUBLIC_KEY'
        }
      });
    }
    
    const token = crypto.randomUUID();
    const expire = Math.floor(Date.now() / 1000) + 2400;
    const signatureString = token + expire;
    const signature = crypto
      .createHmac('sha1', privateKey)
      .update(signatureString)
      .digest('hex');
    
    return NextResponse.json({
      success: true,
      data: {
        token,
        expire,
        signature,
        publicKey
      }
    });
  } catch (error) {
    console.error('ImageKit auth error:', error);
    return NextResponse.json(
      { error: 'Failed to generate ImageKit auth' },
      { status: 500 }
    );
  }
}
