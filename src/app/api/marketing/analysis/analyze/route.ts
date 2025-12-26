import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { url, selectedPlatforms } = body;

    if (!url) {
      return NextResponse.json(
        { success: false, message: 'URL is required' },
        { status: 400 }
      );
    }

    const projectId = `proj_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const analysisId = `analysis_${Date.now()}`;

    const mockAnalysis = {
      success: true,
      data: {
        project: {
          _id: projectId,
          url: url,
          analysis_id: analysisId,
          product: {
            title: 'Analyzed Product',
            brand: extractBrandFromUrl(url),
            category: 'General',
            description: `Product from ${url}`,
            price: null,
            currency: 'USD',
          },
          platforms: selectedPlatforms || ['facebook', 'instagram'],
          createdAt: new Date().toISOString(),
          status: 'completed',
        },
        analysis: {
          id: analysisId,
          competitors: [],
          marketInsights: {
            targetAudience: 'General audience interested in this product category',
            marketTrends: ['Digital marketing growth', 'Social media advertising'],
            opportunities: ['Expand reach on social platforms', 'Target niche audiences'],
          },
          buyerPersonas: [
            {
              id: 'persona_1',
              name: 'Primary Buyer',
              age: '25-45',
              interests: ['Online shopping', 'Quality products'],
              painPoints: ['Finding reliable products', 'Value for money'],
              goals: ['Get quality products', 'Good customer service'],
            },
          ],
          suggestedStrategies: [
            'Use compelling visuals in ads',
            'Highlight unique selling points',
            'Target interest-based audiences',
            'A/B test different ad formats',
          ],
        },
      },
    };

    return NextResponse.json(mockAnalysis);
  } catch (error) {
    console.error('Analysis error:', error);
    return NextResponse.json(
      { success: false, message: 'Failed to analyze URL' },
      { status: 500 }
    );
  }
}

function extractBrandFromUrl(url: string): string {
  try {
    const hostname = new URL(url).hostname;
    const parts = hostname.replace('www.', '').split('.');
    return parts[0].charAt(0).toUpperCase() + parts[0].slice(1);
  } catch {
    return 'Unknown Brand';
  }
}
