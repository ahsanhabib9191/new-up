type LogLevel = 'debug' | 'info' | 'warn' | 'error';

interface LogContext {
  requestId?: string;
  route?: string;
  userId?: string;
  service?: string;
  durationMs?: number;
  [key: string]: unknown;
}

interface LogEntry {
  timestamp: string;
  level: LogLevel;
  msg: string;
  [key: string]: unknown;
}

const LOG_LEVELS: Record<LogLevel, number> = {
  debug: 0,
  info: 1,
  warn: 2,
  error: 3,
};

function getConfiguredLevel(): LogLevel {
  const envLevel = process.env.LOG_LEVEL?.toLowerCase() as LogLevel;
  return LOG_LEVELS[envLevel] !== undefined ? envLevel : 'info';
}

function shouldLog(level: LogLevel): boolean {
  const configuredLevel = getConfiguredLevel();
  return LOG_LEVELS[level] >= LOG_LEVELS[configuredLevel];
}

function formatLogEntry(level: LogLevel, msg: string, context: LogContext = {}): string {
  const entry: LogEntry = {
    timestamp: new Date().toISOString(),
    level,
    msg,
    ...context,
  };

  Object.keys(entry).forEach((key) => {
    if (entry[key] === undefined) {
      delete entry[key];
    }
  });

  return JSON.stringify(entry);
}

export function logDebug(msg: string, context: LogContext = {}): void {
  if (shouldLog('debug')) {
    console.log(formatLogEntry('debug', msg, context));
  }
}

export function logInfo(msg: string, context: LogContext = {}): void {
  if (shouldLog('info')) {
    console.log(formatLogEntry('info', msg, context));
  }
}

export function logWarn(msg: string, context: LogContext = {}): void {
  if (shouldLog('warn')) {
    console.warn(formatLogEntry('warn', msg, context));
  }
}

export function logError(msg: string, context: LogContext = {}): void {
  if (shouldLog('error')) {
    console.error(formatLogEntry('error', msg, context));
  }
}

export function logRequest(
  msg: string,
  context: LogContext & { method?: string; path?: string; status?: number }
): void {
  logInfo(msg, context);
}

export function logServiceCall(
  service: string,
  action: string,
  context: LogContext & { success?: boolean; errorCode?: string }
): void {
  const level = context.success === false ? 'error' : 'info';
  const logFn = level === 'error' ? logError : logInfo;
  logFn(`${service}:${action}`, { service, ...context });
}

export function logCircuitBreaker(
  serviceName: string,
  state: string,
  context: LogContext & { failureCount?: number; action?: string }
): void {
  logWarn(`circuit_breaker:${state}`, { service: serviceName, state, ...context });
}

export function logRetryBudget(
  serviceName: string,
  context: LogContext & { currentCount?: number; maxCount?: number; exhausted?: boolean }
): void {
  const level = context.exhausted ? 'warn' : 'debug';
  const logFn = level === 'warn' ? logWarn : logDebug;
  logFn('retry_budget', { service: serviceName, ...context });
}

export function logDedup(
  hit: boolean,
  context: LogContext & { contentHash?: string }
): void {
  logInfo('dedup_check', { dedupHit: hit, ...context });
}

export function createRequestLogger(requestId: string, route: string) {
  return {
    debug: (msg: string, ctx: LogContext = {}) => logDebug(msg, { requestId, route, ...ctx }),
    info: (msg: string, ctx: LogContext = {}) => logInfo(msg, { requestId, route, ...ctx }),
    warn: (msg: string, ctx: LogContext = {}) => logWarn(msg, { requestId, route, ...ctx }),
    error: (msg: string, ctx: LogContext = {}) => logError(msg, { requestId, route, ...ctx }),
  };
}

export const logger = {
  debug: logDebug,
  info: logInfo,
  warn: logWarn,
  error: (msg: string, error?: Error | unknown, context?: LogContext) => {
    const errorContext = {
      ...context,
      ...(error instanceof Error && {
        errorName: error.name,
        errorMessage: error.message,
      }),
    };
    logError(msg, errorContext);
  },
};

export type { LogLevel, LogContext };
