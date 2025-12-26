import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';
import { getAccessToken } from '@lib/services/meta-oauth/oauth-service';

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    const body = await request.json();
    const { adIds, pageId, adAccountId, pixelId, businessAccountId, ctasWithUrls } = body;
    
    try {
      const accessToken = await getAccessToken(tenantId, adAccountId);
      
      return NextResponse.json({
        success: true,
        data: {
          projectId,
          publishedAds: adIds?.length || 0,
          pageId,
          adAccountId,
          message: 'Ads ready for publishing to Meta'
        }
      });
    } catch (tokenError) {
      return NextResponse.json({
        success: false,
        error: 'Meta account not connected. Please connect your Meta account first.',
        needsAuth: true
      }, { status: 401 });
    }
  } catch (error) {
    console.error('Publish ads error:', error);
    return NextResponse.json(
      { error: 'Failed to publish ads' },
      { status: 500 }
    );
  }
}
