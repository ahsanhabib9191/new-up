export interface AuthUser {
  _id: string;
  email: string;
  name?: string;
  package?: string;
  is_verified?: boolean;
  role?: string;
}

export interface AuthContext {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  error?: string;
}

export interface JWTPayload {
  _id: string;
  email: string;
  name?: string;
  package?: string;
  is_verified?: boolean;
  role?: string;
  iat?: number;
  exp?: number;
}
