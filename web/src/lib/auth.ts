const AUTH_STORAGE_KEY = "ics-auth-session";

export type AuthSession = {
  accessToken: string;
  tenantSlug: string;
  tenantName: string;
  userEmail: string;
  userName: string;
  role: string;
  expiresAt: string;
};

function hasWindow() {
  return typeof window !== "undefined";
}

export function readAuthSession(): AuthSession | null {
  if (!hasWindow()) {
    return null;
  }

  const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
  if (!raw) {
    return null;
  }

  try {
    return JSON.parse(raw) as AuthSession;
  } catch {
    return null;
  }
}

export function writeAuthSession(session: AuthSession) {
  if (!hasWindow()) {
    return;
  }

  window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function clearAuthSession() {
  if (!hasWindow()) {
    return;
  }

  window.localStorage.removeItem(AUTH_STORAGE_KEY);
}

// 仅判断当前是否持有可用 access token，供请求拦截器做前置校验。
export function hasAuthToken(): boolean {
  return Boolean(readAuthSession()?.accessToken);
}
