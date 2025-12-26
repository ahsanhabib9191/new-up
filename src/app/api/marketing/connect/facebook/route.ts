import { NextRequest, NextResponse } from 'next/server';
import { generateAuthorizationUrl, revokeConnection } from '@lib/services/meta-oauth/oauth-service';
import { connectDB } from '@lib/db/client';

export async function GET(request: NextRequest) {
  try {
    await connectDB();
    
    const state = crypto.randomUUID();
    const authUrl = generateAuthorizationUrl(state);
    
    return NextResponse.json({ 
      success: true,
      authUrl,
      state 
    });
  } catch (error) {
    console.error('Meta OAuth initiation error:', error);
    return NextResponse.json(
      { error: 'Failed to initiate Meta authentication' },
      { status: 500 }
    );
  }
}

export async function DELETE(request: NextRequest) {
  try {
    await connectDB();
    
    const authHeader = request.headers.get('authorization');
    if (!authHeader) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const tenantId = request.headers.get('x-tenant-id') || 'default';
    
    await revokeConnection(tenantId);
    
    return NextResponse.json({ 
      success: true,
      message: 'Meta connection disconnected successfully' 
    });
  } catch (error) {
    console.error('Meta disconnect error:', error);
    return NextResponse.json(
      { error: 'Failed to disconnect Meta account' },
      { status: 500 }
    );
  }
}
