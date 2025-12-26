import { z } from 'zod';

const MAX_TEXT_LENGTH = 50000;
const MAX_REQUEST_SIZE = 100 * 1024;

export const paraphraseSchema = z.object({
  text: z.string().min(1, 'Text is required').max(MAX_TEXT_LENGTH, `Text exceeds ${MAX_TEXT_LENGTH} characters`),
  mode: z.string().optional().default('fluency'),
  language: z.string().optional().default('en'),
  tone: z.string().optional(),
  style: z.string().optional(),
});

export const humanizerSchema = z.object({
  text: z.string().min(1, 'Text is required').max(MAX_TEXT_LENGTH, `Text exceeds ${MAX_TEXT_LENGTH} characters`),
  mode: z.string().optional(),
  strength: z.number().min(1).max(10).optional(),
});

export const taggingSchema = z.object({
  text: z.string().min(1, 'Text is required').max(MAX_TEXT_LENGTH, `Text exceeds ${MAX_TEXT_LENGTH} characters`),
  tags: z.array(z.string()).optional(),
});

export const customModeSchema = z.object({
  name: z.string().min(1, 'Mode name is required').max(100, 'Mode name exceeds 100 characters'),
  description: z.string().max(500, 'Description exceeds 500 characters').optional(),
  prompt: z.string().max(2000, 'Prompt exceeds 2000 characters').optional(),
  settings: z.record(z.unknown()).optional(),
});

export interface ValidationResult<T> {
  success: boolean;
  data?: T;
  errors?: string[];
}

export function validateRequest<T>(
  schema: z.ZodSchema<T>,
  data: unknown
): ValidationResult<T> {
  try {
    const parsed = schema.parse(data);
    return { success: true, data: parsed };
  } catch (error) {
    if (error instanceof z.ZodError) {
      return {
        success: false,
        errors: error.issues.map(e => `${e.path.join('.')}: ${e.message}`),
      };
    }
    return {
      success: false,
      errors: ['Invalid request format'],
    };
  }
}

export function checkRequestSize(contentLength: string | null): boolean {
  if (!contentLength) return true;
  const size = parseInt(contentLength, 10);
  return !isNaN(size) && size <= MAX_REQUEST_SIZE;
}

export function sanitizeErrorMessage(error: unknown): string {
  if (error instanceof Error) {
    const message = error.message.toLowerCase();
    if (message.includes('unauthorized') || message.includes('authentication')) {
      return 'Authentication required';
    }
    if (message.includes('forbidden') || message.includes('permission')) {
      return 'Access denied';
    }
    if (message.includes('not found')) {
      return 'Resource not found';
    }
    if (message.includes('timeout')) {
      return 'Request timed out. Please try again.';
    }
    if (message.includes('rate limit') || message.includes('too many')) {
      return 'Too many requests. Please slow down.';
    }
  }
  return 'An error occurred. Please try again.';
}

export function sanitizeBackendError(errorData: { message?: string; error?: string; code?: string }): string {
  const sensitivePatterns = [
    /internal server/i,
    /database/i,
    /mongodb/i,
    /redis/i,
    /connection refused/i,
    /econnrefused/i,
    /timeout/i,
    /stack trace/i,
    /at \w+\.\w+/,
    /node_modules/i,
    /\.ts:\d+/,
    /\.js:\d+/,
  ];

  const message = errorData.message || errorData.error || 'Request failed';
  
  for (const pattern of sensitivePatterns) {
    if (pattern.test(message)) {
      return 'Service temporarily unavailable. Please try again.';
    }
  }

  if (message.toLowerCase().includes('unauthorized')) {
    return 'Please log in to continue';
  }

  return message;
}
