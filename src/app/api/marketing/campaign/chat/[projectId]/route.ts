import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    const body = await request.json();
    const { message } = body;
    
    return NextResponse.json({
      success: true,
      data: {
        projectId,
        response: `Campaign chat endpoint ready for project ${projectId}. Your message: "${message}"`,
        timestamp: new Date().toISOString()
      }
    });
  } catch (error) {
    console.error('Campaign chat error:', error);
    return NextResponse.json(
      { error: 'Failed to process chat message' },
      { status: 500 }
    );
  }
}
