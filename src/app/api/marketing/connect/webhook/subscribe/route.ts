import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';

export async function POST(request: NextRequest) {
  try {
    await connectDB();
    const body = await request.json();
    const { pageId } = body;
    
    return NextResponse.json({
      success: true,
      data: {
        pageId,
        subscribed: true,
        message: 'Webhook subscription endpoint ready'
      }
    });
  } catch (error) {
    console.error('Subscribe webhook error:', error);
    return NextResponse.json(
      { error: 'Failed to subscribe webhook' },
      { status: 500 }
    );
  }
}
