import { NextRequest } from 'next/server';
import { proxyRequest } from '@/lib/api/proxy';
import { paraphraseSchema } from '@/lib/api/validation';

const LANGUAGE_MAP: Record<string, string> = {
  'English (US)': 'en',
  'English (UK)': 'en',
  'French': 'fr',
  'Spanish': 'es',
  'German': 'de',
  'Bangla': 'bn',
  'Hindi': 'hi',
  'Arabic': 'ar',
  'Chinese': 'zh',
  'Japanese': 'ja',
  'Korean': 'ko',
  'Portuguese': 'pt',
  'Russian': 'ru',
  'Italian': 'it',
};

interface FrontendPayload {
  text: string;
  freeze?: string;
  language?: string;
  mode?: string;
  synonym?: string;
  socketId?: string;
  eventId?: string;
  variant_count?: number;
}

interface BackendPayload {
  text: string;
  mode: string;
  language: string;
  preserve_terms: string[];
  preserve_formatting: boolean;
  enable_deep_understanding: boolean;
  session_id?: string;
  variant_count?: number;
}

interface BackendResponse {
  original_text: string;
  paraphrased_text: string;
  segments?: Array<{ text: string; type: string }>;
  mode: string;
  language: string;
  cached?: boolean;
  latency_ms?: number;
  provider?: string;
  model?: string;
  extracted?: {
    entities: Array<{ text: string; type: string; role: string; preserve: boolean }>;
    relationships: Array<{ text: string; source: string; target: string; type: string }>;
    preserve_terms: string[];
    domain: string;
  };
  validation?: {
    is_valid: boolean;
    quality_score: number;
    terms_preserved: number;
    terms_expected: number;
    issues: Array<{ type: string; message: string; severity: string }>;
  };
  auto_frozen_terms?: string[];
}

interface FrontendResponse {
  success: boolean;
  response: {
    plain: string;
    tagging?: Array<{ index: number; data: Array<{ word: string; type: string; synonyms: string[] }> }>;
    synonyms?: Array<{ index: number; data: Array<{ word: string; type: string; synonyms: string[] }> }>;
  };
  metadata?: {
    mode: string;
    language: string;
    cached: boolean;
    latency_ms: number;
    provider: string;
    model: string;
    quality_score: number;
    auto_frozen_terms: string[];
  };
}

function transformFrontendToBackend(frontendBody: FrontendPayload): BackendPayload {
  const preserveTerms = frontendBody.freeze 
    ? frontendBody.freeze.split(',').map(t => t.trim()).filter(Boolean)
    : [];
  
  const language = frontendBody.language 
    ? (LANGUAGE_MAP[frontendBody.language] || frontendBody.language.toLowerCase().slice(0, 2))
    : 'en';

  return {
    text: frontendBody.text,
    mode: (frontendBody.mode || 'standard').toLowerCase(),
    language,
    preserve_terms: preserveTerms,
    preserve_formatting: true,
    enable_deep_understanding: true,
    session_id: frontendBody.eventId,
    variant_count: frontendBody.variant_count || 1,
  };
}

function transformBackendToFrontend(backendResponse: BackendResponse): FrontendResponse {
  const paraphrasedText = backendResponse.paraphrased_text || '';
  
  const sentences = paraphrasedText.split(/(?<=[.!?])\s+/).filter(Boolean);
  const tagging = sentences.map((sentence, index) => ({
    index,
    data: sentence.split(/\s+/).map(word => ({
      word: word.replace(/[{}]/g, ''),
      type: 'none',
      synonyms: [],
    })),
  }));

  return {
    success: true,
    response: {
      plain: paraphrasedText,
      tagging,
      synonyms: tagging,
    },
    metadata: {
      mode: backendResponse.mode,
      language: backendResponse.language,
      cached: backendResponse.cached || false,
      latency_ms: backendResponse.latency_ms || 0,
      provider: backendResponse.provider || 'unknown',
      model: backendResponse.model || 'unknown',
      quality_score: backendResponse.validation?.quality_score || 1.0,
      auto_frozen_terms: backendResponse.auto_frozen_terms || [],
    },
  };
}

export async function POST(request: NextRequest) {
  return proxyRequest(request, {
    targetPath: '/api/v1/paraphrase',
    timeout: 60000,
    validationSchema: paraphraseSchema,
    transformRequest: transformFrontendToBackend,
    transformResponse: transformBackendToFrontend,
    enableRateLimit: true,
    enableIdempotency: true,
    enableCostTracking: true,
    enableContentDedup: true,
  });
}
