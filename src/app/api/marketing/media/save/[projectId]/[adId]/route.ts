import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string; adId: string }> }
) {
  try {
    await connectDB();
    const { projectId, adId } = await params;
    const body = await request.json();
    const { mediaUrl, mediaType } = body;
    
    return NextResponse.json({
      success: true,
      data: {
        projectId,
        adId,
        mediaUrl,
        mediaType,
        message: 'Media saved successfully'
      }
    });
  } catch (error) {
    console.error('Save media error:', error);
    return NextResponse.json(
      { error: 'Failed to save media' },
      { status: 500 }
    );
  }
}
