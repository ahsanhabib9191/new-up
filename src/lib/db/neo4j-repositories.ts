import { runQuery, runSingleQuery } from './neo4j-client';

export interface ParaphraseHistoryRecord {
  id: string;
  originalText: string;
  paraphrasedText: string;
  mode: string;
  createdAt: string;
}

export interface CustomModeRecord {
  id: string;
  name: string;
  description: string;
  prompt: string;
  isActive: boolean;
  createdAt: string;
}

export interface AutoFreezeTermRecord {
  id: string;
  term: string;
  isDisabled: boolean;
  createdAt: string;
}

export interface FileHistoryRecord {
  id: string;
  fileName: string;
  fileType: string;
  content: string;
  toolType: string;
  createdAt: string;
}

export const paraphraseHistoryRepo = {
  async findByUserId(
    userId: string,
    page: number = 1,
    limit: number = 20
  ): Promise<{ history: ParaphraseHistoryRecord[]; total: number }> {
    const skip = (page - 1) * limit;
    
    const [historyResults, countResult] = await Promise.all([
      runQuery<{ h: ParaphraseHistoryRecord }>(
        `MATCH (u:User {id: $userId})-[:HAS_HISTORY]->(h:ParaphraseHistory)
         RETURN h
         ORDER BY h.createdAt DESC
         SKIP $skip LIMIT $limit`,
        { userId, skip, limit }
      ),
      runSingleQuery<{ count: number }>(
        `MATCH (u:User {id: $userId})-[:HAS_HISTORY]->(h:ParaphraseHistory)
         RETURN count(h) as count`,
        { userId }
      ),
    ]);

    return {
      history: historyResults.map((r) => ({
        id: r.h.id,
        originalText: r.h.originalText,
        paraphrasedText: r.h.paraphrasedText,
        mode: r.h.mode,
        createdAt: r.h.createdAt,
      })),
      total: countResult?.count || 0,
    };
  },

  async create(
    userId: string,
    data: Omit<ParaphraseHistoryRecord, 'id' | 'createdAt'>
  ): Promise<ParaphraseHistoryRecord | null> {
    const id = `ph_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const createdAt = new Date().toISOString();

    const result = await runSingleQuery<{ h: ParaphraseHistoryRecord }>(
      `MERGE (u:User {id: $userId})
       CREATE (h:ParaphraseHistory {
         id: $id,
         originalText: $originalText,
         paraphrasedText: $paraphrasedText,
         mode: $mode,
         createdAt: $createdAt
       })
       CREATE (u)-[:HAS_HISTORY]->(h)
       RETURN h`,
      { userId, id, createdAt, ...data }
    );

    return result
      ? {
          id: result.h.id,
          originalText: result.h.originalText,
          paraphrasedText: result.h.paraphrasedText,
          mode: result.h.mode,
          createdAt: result.h.createdAt,
        }
      : null;
  },
};

export const customModeRepo = {
  async findByUserId(userId: string): Promise<CustomModeRecord[]> {
    const results = await runQuery<{ m: CustomModeRecord }>(
      `MATCH (u:User {id: $userId})-[:HAS_MODE]->(m:CustomMode {isActive: true})
       RETURN m
       ORDER BY m.createdAt DESC`,
      { userId }
    );

    return results.map((r) => ({
      id: r.m.id,
      name: r.m.name,
      description: r.m.description,
      prompt: r.m.prompt,
      isActive: r.m.isActive,
      createdAt: r.m.createdAt,
    }));
  },

  async upsert(
    userId: string,
    data: { name: string; description: string; prompt: string }
  ): Promise<CustomModeRecord | null> {
    const id = `cm_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const createdAt = new Date().toISOString();

    const result = await runSingleQuery<{ m: CustomModeRecord }>(
      `MERGE (u:User {id: $userId})
       MERGE (u)-[:HAS_MODE]->(m:CustomMode {name: $name})
       ON CREATE SET 
         m.id = $id,
         m.description = $description,
         m.prompt = $prompt,
         m.isActive = true,
         m.createdAt = $createdAt
       ON MATCH SET 
         m.description = $description,
         m.prompt = $prompt,
         m.isActive = true
       RETURN m`,
      { userId, id, createdAt, ...data }
    );

    return result
      ? {
          id: result.m.id,
          name: result.m.name,
          description: result.m.description,
          prompt: result.m.prompt,
          isActive: result.m.isActive,
          createdAt: result.m.createdAt,
        }
      : null;
  },

  async delete(userId: string, modeId: string): Promise<boolean> {
    const result = await runSingleQuery<{ deleted: boolean }>(
      `MATCH (u:User {id: $userId})-[:HAS_MODE]->(m:CustomMode {id: $modeId})
       SET m.isActive = false
       RETURN true as deleted`,
      { userId, modeId }
    );
    return result?.deleted || false;
  },
};

export const autoFreezeTermRepo = {
  async findByUserId(userId: string): Promise<AutoFreezeTermRecord[]> {
    const results = await runQuery<{ t: AutoFreezeTermRecord }>(
      `MATCH (u:User {id: $userId})-[:HAS_FREEZE_TERM]->(t:AutoFreezeTerm {isDisabled: false})
       RETURN t
       ORDER BY t.createdAt DESC`,
      { userId }
    );

    return results.map((r) => ({
      id: r.t.id,
      term: r.t.term,
      isDisabled: r.t.isDisabled,
      createdAt: r.t.createdAt,
    }));
  },

  async create(
    userId: string,
    term: string
  ): Promise<AutoFreezeTermRecord | null> {
    const id = `aft_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const createdAt = new Date().toISOString();

    const result = await runSingleQuery<{ t: AutoFreezeTermRecord }>(
      `MERGE (u:User {id: $userId})
       CREATE (t:AutoFreezeTerm {
         id: $id,
         term: $term,
         isDisabled: false,
         createdAt: $createdAt
       })
       CREATE (u)-[:HAS_FREEZE_TERM]->(t)
       RETURN t`,
      { userId, id, term, createdAt }
    );

    return result
      ? {
          id: result.t.id,
          term: result.t.term,
          isDisabled: result.t.isDisabled,
          createdAt: result.t.createdAt,
        }
      : null;
  },

  async delete(userId: string, termId: string): Promise<boolean> {
    const result = await runSingleQuery<{ deleted: boolean }>(
      `MATCH (u:User {id: $userId})-[:HAS_FREEZE_TERM]->(t:AutoFreezeTerm {id: $termId})
       SET t.isDisabled = true
       RETURN true as deleted`,
      { userId, termId }
    );
    return result?.deleted || false;
  },
};

export const fileHistoryRepo = {
  async findByUserId(
    userId: string,
    page: number = 1,
    limit: number = 10
  ): Promise<{ files: FileHistoryRecord[]; total: number }> {
    const skip = (page - 1) * limit;

    const [fileResults, countResult] = await Promise.all([
      runQuery<{ f: FileHistoryRecord }>(
        `MATCH (u:User {id: $userId})-[:HAS_FILE]->(f:FileHistory)
         RETURN f
         ORDER BY f.createdAt DESC
         SKIP $skip LIMIT $limit`,
        { userId, skip, limit }
      ),
      runSingleQuery<{ count: number }>(
        `MATCH (u:User {id: $userId})-[:HAS_FILE]->(f:FileHistory)
         RETURN count(f) as count`,
        { userId }
      ),
    ]);

    return {
      files: fileResults.map((r) => ({
        id: r.f.id,
        fileName: r.f.fileName,
        fileType: r.f.fileType,
        content: r.f.content,
        toolType: r.f.toolType,
        createdAt: r.f.createdAt,
      })),
      total: countResult?.count || 0,
    };
  },

  async create(
    userId: string,
    data: Omit<FileHistoryRecord, 'id' | 'createdAt'>
  ): Promise<FileHistoryRecord | null> {
    const id = `fh_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    const createdAt = new Date().toISOString();

    const result = await runSingleQuery<{ f: FileHistoryRecord }>(
      `MERGE (u:User {id: $userId})
       CREATE (f:FileHistory {
         id: $id,
         fileName: $fileName,
         fileType: $fileType,
         content: $content,
         toolType: $toolType,
         createdAt: $createdAt
       })
       CREATE (u)-[:HAS_FILE]->(f)
       RETURN f`,
      { userId, id, createdAt, ...data }
    );

    return result
      ? {
          id: result.f.id,
          fileName: result.f.fileName,
          fileType: result.f.fileType,
          content: result.f.content,
          toolType: result.f.toolType,
          createdAt: result.f.createdAt,
        }
      : null;
  },
};
