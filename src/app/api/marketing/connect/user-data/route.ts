import { NextRequest, NextResponse } from 'next/server';
import { getAccessToken, getUserInfo, getUserAdAccounts } from '@lib/services/meta-oauth/oauth-service';
import { MetaConnectionModel } from '@lib/db/models/MetaConnection';
import { connectDB } from '@lib/db/client';

export async function GET(request: NextRequest) {
  try {
    await connectDB();
    
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    
    const connection = await MetaConnectionModel.findOne({ 
      tenantId, 
      status: 'ACTIVE' 
    });
    
    if (!connection) {
      return NextResponse.json({ 
        success: true,
        connected: false,
        data: null 
      });
    }
    
    const accessToken = connection.getAccessToken();
    
    const userInfo = await getUserInfo(accessToken);
    const adAccounts = await getUserAdAccounts(accessToken, userInfo.id);
    
    return NextResponse.json({
      success: true,
      connected: true,
      data: {
        user: userInfo,
        adAccounts,
        selectedPageIds: connection.selectedPageIds || [],
        selectedBusinessAccountId: connection.selectedBusinessAccountId || null,
        selectedAdsAccountId: connection.selectedAdsAccountId || null,
      }
    });
  } catch (error) {
    console.error('Get user data error:', error);
    return NextResponse.json(
      { error: 'Failed to fetch user data' },
      { status: 500 }
    );
  }
}
