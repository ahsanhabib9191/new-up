import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    
    return NextResponse.json({
      success: true,
      data: {
        projectId,
        history: [],
        message: 'Chat history endpoint ready'
      }
    });
  } catch (error) {
    console.error('Get chat history error:', error);
    return NextResponse.json(
      { error: 'Failed to get chat history' },
      { status: 500 }
    );
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    
    return NextResponse.json({
      success: true,
      message: `Chat history cleared for project ${projectId}`
    });
  } catch (error) {
    console.error('Clear chat history error:', error);
    return NextResponse.json(
      { error: 'Failed to clear chat history' },
      { status: 500 }
    );
  }
}
