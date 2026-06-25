const STORAGE_KEY = "ics-recent-sessions";
const MAX_SESSIONS = 5;

export type RecentSession = {
  sessionId: string;
  preview: string;
  updatedAt: string;
};

function hasWindow() {
  return typeof window !== "undefined";
}

export function readRecentSessions(): RecentSession[] {
  if (!hasWindow()) {
    return [];
  }

  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return [];
  }

  try {
    const parsed = JSON.parse(raw) as RecentSession[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function writeRecentSession(session: RecentSession) {
  if (!hasWindow()) {
    return;
  }

  const current = readRecentSessions().filter((item) => item.sessionId !== session.sessionId);
  const next = [session, ...current].slice(0, MAX_SESSIONS);
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
}
