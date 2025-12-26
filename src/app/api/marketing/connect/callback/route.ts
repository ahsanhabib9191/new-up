import { NextRequest, NextResponse } from 'next/server';
import { 
  exchangeCodeForToken, 
  exchangeForLongLivedToken,
  getUserInfo,
  saveMetaConnection 
} from '@lib/services/meta-oauth/oauth-service';
import { connectDB } from '@lib/db/client';

export async function GET(request: NextRequest) {
  try {
    await connectDB();
    
    const searchParams = request.nextUrl.searchParams;
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const error = searchParams.get('error');
    
    if (error) {
      console.error('Meta OAuth error:', error);
      return NextResponse.redirect(
        new URL('/marketing-automation?error=oauth_denied', request.url)
      );
    }
    
    if (!code) {
      return NextResponse.redirect(
        new URL('/marketing-automation?error=no_code', request.url)
      );
    }
    
    const tokenResponse = await exchangeCodeForToken(code);
    const longLivedToken = await exchangeForLongLivedToken(tokenResponse.access_token);
    const userInfo = await getUserInfo(longLivedToken.access_token);
    
    const tenantId = state || 'default';
    
    await saveMetaConnection(
      tenantId,
      longLivedToken.access_token,
      userInfo.id,
      userInfo.name,
      userInfo.email
    );
    
    return NextResponse.redirect(
      new URL('/marketing-automation?success=connected', request.url)
    );
  } catch (error) {
    console.error('Meta OAuth callback error:', error);
    return NextResponse.redirect(
      new URL('/marketing-automation?error=oauth_failed', request.url)
    );
  }
}
