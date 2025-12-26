import { NextRequest, NextResponse } from 'next/server';
import { connectToDatabase } from '@/lib/db/connection';
import { healthCheck as neo4jHealthCheck } from '@/lib/db/neo4j-client';
import {
  paraphraseHistoryRepo,
  customModeRepo,
  autoFreezeTermRepo,
  fileHistoryRepo,
} from '@/lib/db/neo4j-repositories';
import { FileHistory, CustomMode, AutoFreezeTerm, ParaphraseHistory } from '@/lib/db/models';
import { extractAuthFromRequest } from '@/lib/auth';

const IS_DEVELOPMENT = process.env.NODE_ENV === 'development';

function extractUserId(request: NextRequest): string | null {
  const authContext = extractAuthFromRequest(request);
  if (!authContext.isAuthenticated || !authContext.user) return null;
  return authContext.user._id || authContext.user.email || 'anonymous';
}

function createErrorResponse(message: string, status: number = 500) {
  return NextResponse.json({ success: false, error: message }, { status });
}

function createSuccessResponse(data: unknown, status: number = 200) {
  return NextResponse.json({ success: true, data }, { status });
}

async function isNeo4jAvailable(): Promise<boolean> {
  try {
    const health = await neo4jHealthCheck();
    return health.healthy;
  } catch {
    return false;
  }
}

export async function handleFileHistoriesGet(request: NextRequest): Promise<NextResponse> {
  try {
    const userId = extractUserId(request);
    if (!userId) {
      return NextResponse.json({ data: [], meta: { page: 1, limit: 10, total: 0 } });
    }

    const url = new URL(request.url);
    const page = parseInt(url.searchParams.get('page') || '1');
    const limit = parseInt(url.searchParams.get('limit') || '10');

    if (await isNeo4jAvailable()) {
      const result = await fileHistoryRepo.findByUserId(userId, page, limit);
      const files = result.files.map((f) => ({
        _id: f.id,
        fileName: f.fileName,
        fileType: f.fileType,
        content: f.content,
        toolType: f.toolType,
        createdAt: f.createdAt,
      }));
      return NextResponse.json({ 
        data: files, 
        meta: { page, limit, total: result.total } 
      });
    }

    const db = await connectToDatabase();
    if (!db) {
      return NextResponse.json({ data: [], meta: { page, limit, total: 0 } });
    }

    const skip = (page - 1) * limit;
    const [files, total] = await Promise.all([
      FileHistory.find({ userId })
        .sort({ createdAt: -1 })
        .skip(skip)
        .limit(limit)
        .lean(),
      FileHistory.countDocuments({ userId }),
    ]);

    const mappedFiles = files.map((f) => ({
      _id: f._id,
      fileName: f.fileName,
      fileType: f.fileType,
      content: f.content,
      toolType: f.toolType,
      createdAt: f.createdAt,
    }));

    return NextResponse.json({ 
      data: mappedFiles, 
      meta: { page, limit, total } 
    });
  } catch (error) {
    console.error('[Local Handler] file-histories error:', error);
    return NextResponse.json({ data: [], meta: { page: 1, limit: 10, total: 0 } });
  }
}

export async function handleCustomModesGet(request: NextRequest): Promise<NextResponse> {
  try {
    const userId = extractUserId(request);
    if (!userId) {
      return createSuccessResponse({ modes: [] });
    }

    if (await isNeo4jAvailable()) {
      const modes = await customModeRepo.findByUserId(userId);
      return createSuccessResponse({
        modes: modes.map((m) => ({
          _id: m.id,
          name: m.name,
          description: m.description,
          prompt: m.prompt,
          createdAt: m.createdAt,
        })),
      });
    }

    const db = await connectToDatabase();
    if (!db) {
      return createSuccessResponse({ modes: [] });
    }

    const modes = await CustomMode.find({ userId, isActive: true })
      .sort({ createdAt: -1 })
      .lean();

    return createSuccessResponse({
      modes: modes.map((m) => ({
        _id: m._id,
        name: m.name,
        description: m.description,
        prompt: m.prompt,
        createdAt: m.createdAt,
      })),
    });
  } catch (error) {
    console.error('[Local Handler] custom-modes error:', error);
    return createSuccessResponse({ modes: [] });
  }
}

export async function handleCustomModesPost(request: NextRequest): Promise<NextResponse> {
  try {
    const userId = extractUserId(request);
    if (!userId) {
      return createErrorResponse('Authentication required', 401);
    }

    const body = await request.json();
    const { name, description, prompt } = body;

    if (!name || !prompt) {
      return createErrorResponse('Name and prompt are required', 400);
    }

    if (await isNeo4jAvailable()) {
      const mode = await customModeRepo.upsert(userId, {
        name,
        description: description || '',
        prompt,
      });

      if (!mode) {
        return createErrorResponse('Failed to create custom mode', 500);
      }

      return createSuccessResponse(
        {
          _id: mode.id,
          name: mode.name,
          description: mode.description,
          prompt: mode.prompt,
          createdAt: mode.createdAt,
        },
        201
      );
    }

    const db = await connectToDatabase();
    if (!db) {
      return createErrorResponse('Database not available', 503);
    }

    const mode = await CustomMode.findOneAndUpdate(
      { userId, name },
      { userId, name, description: description || '', prompt, isActive: true },
      { upsert: true, new: true }
    );

    return createSuccessResponse(
      {
        _id: mode._id,
        name: mode.name,
        description: mode.description,
        prompt: mode.prompt,
        createdAt: mode.createdAt,
      },
      201
    );
  } catch (error) {
    console.error('[Local Handler] custom-modes POST error:', error);
    return createErrorResponse('Failed to create custom mode', 500);
  }
}

export async function handleAutoFreezeTermsGet(request: NextRequest): Promise<NextResponse> {
  try {
    const userId = extractUserId(request);
    if (!userId) {
      return createSuccessResponse({ terms: [] });
    }

    if (await isNeo4jAvailable()) {
      const terms = await autoFreezeTermRepo.findByUserId(userId);
      return createSuccessResponse({
        terms: terms.map((t) => ({
          _id: t.id,
          term: t.term,
          createdAt: t.createdAt,
        })),
      });
    }

    const db = await connectToDatabase();
    if (!db) {
      return createSuccessResponse({ terms: [] });
    }

    const terms = await AutoFreezeTerm.find({ userId, isDisabled: true })
      .sort({ createdAt: -1 })
      .lean();

    return createSuccessResponse({
      terms: terms.map((t) => ({
        _id: t._id,
        term: t.term,
        createdAt: t.createdAt,
      })),
    });
  } catch (error) {
    console.error('[Local Handler] auto-freeze-terms error:', error);
    return createSuccessResponse({ terms: [] });
  }
}

export async function handleHistoryGet(request: NextRequest): Promise<NextResponse> {
  try {
    const userId = extractUserId(request);
    if (!userId) {
      // Frontend expects a raw array, not wrapped in {success, data}
      return NextResponse.json([]);
    }

    const url = new URL(request.url);
    const page = parseInt(url.searchParams.get('page') || '1');
    const limit = parseInt(url.searchParams.get('limit') || '20');

    if (await isNeo4jAvailable()) {
      const result = await paraphraseHistoryRepo.findByUserId(userId, page, limit);
      // Frontend expects a raw array
      return NextResponse.json(
        result.history.map((h) => ({
          _id: h.id,
          originalText: h.originalText,
          paraphrasedText: h.paraphrasedText,
          mode: h.mode,
          timestamp: h.createdAt,
          createdAt: h.createdAt,
        }))
      );
    }

    const db = await connectToDatabase();
    if (!db) {
      return NextResponse.json([]);
    }

    const skip = (page - 1) * limit;
    const history = await ParaphraseHistory.find({ userId })
      .sort({ createdAt: -1 })
      .skip(skip)
      .limit(limit)
      .lean();

    // Frontend expects a raw array with 'timestamp' field
    return NextResponse.json(
      history.map((h) => ({
        _id: h._id,
        originalText: h.originalText,
        paraphrasedText: h.paraphrasedText,
        mode: h.mode,
        timestamp: h.createdAt,
        createdAt: h.createdAt,
      }))
    );
  } catch (error) {
    console.error('[Local Handler] history error:', error);
    return NextResponse.json([]);
  }
}

export function shouldUseLocalHandler(): boolean {
  return IS_DEVELOPMENT;
}
