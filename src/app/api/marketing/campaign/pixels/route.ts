import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';
import { getAccessToken } from '@lib/services/meta-oauth/oauth-service';

const META_API_VERSION = process.env.META_API_VERSION || 'v21.0';

export async function POST(request: NextRequest) {
  try {
    await connectDB();
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    const body = await request.json();
    const { businessAccountId } = body;
    
    try {
      const accessToken = await getAccessToken(tenantId);
      
      const pixelsUrl = new URL(`https://graph.facebook.com/${META_API_VERSION}/${businessAccountId}/adspixels`);
      pixelsUrl.searchParams.set('fields', 'id,name,code,creation_time');
      pixelsUrl.searchParams.set('access_token', accessToken);
      
      const response = await fetch(pixelsUrl.toString());
      const data = await response.json();
      
      return NextResponse.json({
        success: true,
        data: {
          pixels: data.data || [],
        }
      });
    } catch (tokenError) {
      return NextResponse.json({
        success: true,
        data: {
          pixels: [],
          message: 'Connect Meta account to access pixels'
        }
      });
    }
  } catch (error) {
    console.error('Get pixels error:', error);
    return NextResponse.json(
      { error: 'Failed to get pixels' },
      { status: 500 }
    );
  }
}
