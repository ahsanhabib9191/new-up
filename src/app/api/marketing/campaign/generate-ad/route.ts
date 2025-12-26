import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';

export async function POST(request: NextRequest) {
  try {
    await connectDB();
    const body = await request.json();
    const { product, persona, awareness_stage, format, angle } = body;
    
    return NextResponse.json({
      success: true,
      data: {
        headline: `Amazing ${product} for ${persona}`,
        body: `Discover our incredible ${product} designed specifically for ${persona}. Perfect for those in the ${awareness_stage} stage.`,
        callToAction: 'Learn More',
        format,
        angle: angle || 'benefit-focused',
        message: 'Ad generation endpoint ready - connect your AI service for full generation'
      }
    });
  } catch (error) {
    console.error('Generate ad error:', error);
    return NextResponse.json(
      { error: 'Failed to generate ad' },
      { status: 500 }
    );
  }
}
