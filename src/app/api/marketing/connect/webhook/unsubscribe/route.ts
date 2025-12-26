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
        subscribed: false,
        message: 'Webhook unsubscribed successfully'
      }
    });
  } catch (error) {
    console.error('Unsubscribe webhook error:', error);
    return NextResponse.json(
      { error: 'Failed to unsubscribe webhook' },
      { status: 500 }
    );
  }
}
