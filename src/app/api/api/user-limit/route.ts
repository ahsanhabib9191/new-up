import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  const pricingTiers = [
    {
      type: 'free',
      pricing_features: [
        { type: 'aiDetector', word_limit: 180 },
        { type: 'humanizer', word_limit: 180 },
        { type: 'grammar', word_limit: 180 },
        { type: 'plagiarism', word_limit: 180 },
        { type: 'paraphrase', word_limit: 180 },
        { type: 'summarize', word_limit: 180 },
        { type: 'translate', word_limit: 180 },
        { type: 'agents', word_limit: 10 },
        { type: 'marketing', word_limit: 10 },
      ]
    },
    {
      type: 'starter',
      pricing_features: [
        { type: 'aiDetector', word_limit: 500 },
        { type: 'humanizer', word_limit: 500 },
        { type: 'grammar', word_limit: 500 },
        { type: 'plagiarism', word_limit: 500 },
        { type: 'paraphrase', word_limit: 500 },
        { type: 'summarize', word_limit: 500 },
        { type: 'translate', word_limit: 500 },
        { type: 'agents', word_limit: 50 },
        { type: 'marketing', word_limit: 50 },
      ]
    },
    {
      type: 'premium',
      pricing_features: [
        { type: 'aiDetector', word_limit: 1000 },
        { type: 'humanizer', word_limit: 1000 },
        { type: 'grammar', word_limit: 1000 },
        { type: 'plagiarism', word_limit: 1000 },
        { type: 'paraphrase', word_limit: 1000 },
        { type: 'summarize', word_limit: 1000 },
        { type: 'translate', word_limit: 1000 },
        { type: 'agents', word_limit: 100 },
        { type: 'marketing', word_limit: 100 },
      ]
    }
  ];

  return NextResponse.json(pricingTiers);
}
