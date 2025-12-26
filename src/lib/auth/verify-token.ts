import jwt from 'jsonwebtoken';
import type { AuthContext, AuthUser, JWTPayload } from './types';

const JWT_SECRET = process.env.JWT_SECRET || process.env.NEXTAUTH_SECRET || 'secret';

export type AuthFailureReason = 
  | 'missing_token' 
  | 'invalid_format' 
  | 'malformed_token' 
  | 'invalid_signature' 
  | 'token_expired';

export interface AuthContextWithReason extends AuthContext {
  failureReason?: AuthFailureReason;
}

export function verifyToken(authHeader: string | null): AuthContextWithReason {
  if (!authHeader) {
    return {
      user: null,
      token: null,
      isAuthenticated: false,
      error: 'No authorization header',
      failureReason: 'missing_token',
    };
  }

  if (!authHeader.toLowerCase().startsWith('bearer ')) {
    return {
      user: null,
      token: null,
      isAuthenticated: false,
      error: 'Invalid authorization format',
      failureReason: 'invalid_format',
    };
  }

  const token = authHeader.substring(7).trim();
  
  if (!token) {
    return {
      user: null,
      token: null,
      isAuthenticated: false,
      error: 'No token provided',
      failureReason: 'missing_token',
    };
  }

  try {
    const decoded = jwt.verify(token, JWT_SECRET) as JWTPayload;
    
    const user: AuthUser = {
      _id: decoded._id,
      email: decoded.email,
      name: decoded.name,
      package: decoded.package,
      is_verified: decoded.is_verified,
      role: decoded.role,
    };

    return {
      user,
      token,
      isAuthenticated: true,
    };
  } catch (err) {
    if (err instanceof jwt.TokenExpiredError) {
      return {
        user: null,
        token: null,
        isAuthenticated: false,
        error: 'Token expired',
        failureReason: 'token_expired',
      };
    }
    
    if (err instanceof jwt.JsonWebTokenError) {
      const isSignatureError = err.message.includes('signature') || err.message.includes('invalid');
      return {
        user: null,
        token: null,
        isAuthenticated: false,
        error: 'Invalid token',
        failureReason: isSignatureError ? 'invalid_signature' : 'malformed_token',
      };
    }
    
    return {
      user: null,
      token: null,
      isAuthenticated: false,
      error: 'Invalid token',
      failureReason: 'malformed_token',
    };
  }
}

export function extractAuthFromRequest(request: Request): AuthContextWithReason {
  const authHeader = request.headers.get('Authorization');
  return verifyToken(authHeader);
}
