import { clearAuthSession, hasAuthToken, readAuthSession } from "@/lib/auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

// 全局事件通道：请求拦截器发出，<ApiGuard /> 统一消费。
export const API_NOTICE_UNAUTHORIZED = "ics:api-unauthorized";
export const API_NOTICE_ERROR = "ics:api-error";

// 不需要登录态的公开接口，跳过 token 前置校验。
const PUBLIC_PATHS = ["/api/auth/login"];

type ApiEnvelope<T> = {
  code: string;
  message: string;
  data: T;
};

export class ApiError extends Error {
  status: number;
  detail: string | null;

  constructor(message: string, status: number, detail?: string | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail ?? null;
  }
}

function isPublicPath(path: string) {
  return PUBLIC_PATHS.some((publicPath) => path === publicPath || path.startsWith(`${publicPath}/`));
}

function dispatchNotice(type: string, detail: { message: string; status?: number }) {
  if (typeof window === "undefined") {
    return;
  }

  window.dispatchEvent(new CustomEvent(type, { detail }));
}

function buildAuthHeader() {
  if (typeof window === "undefined") {
    return {};
  }

  const session = readAuthSession();
  if (!session?.accessToken) {
    return {};
  }

  return { Authorization: `Bearer ${session.accessToken}` };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // 前置拦截：非公开接口必须携带 token，否则直接拦截并发统一事件。
  if (!isPublicPath(path) && !hasAuthToken()) {
    dispatchNotice(API_NOTICE_UNAUTHORIZED, {
      message: "未登录或登录信息丢失，请先登录。",
      status: 401,
    });
    throw new ApiError("Missing auth token", 401, "missing_token");
  }

  const authHeader = buildAuthHeader();
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  for (const [key, value] of Object.entries(authHeader)) {
    headers.set(key, value);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
  } catch (networkError) {
    const message =
      networkError instanceof Error
        ? `网络异常 / Network error: ${networkError.message}`
        : "网络异常 / Network error";
    dispatchNotice(API_NOTICE_ERROR, { message });
    throw new ApiError(message, 0, "network_error");
  }

  if (!response.ok) {
    let detail: string | null = null;

    try {
      const payload = (await response.json()) as { detail?: string; message?: string };
      detail = payload.detail ?? payload.message ?? null;
    } catch {
      detail = null;
    }

    // 401 统一处理：清掉本地 session 并通知全局跳登录。
    if (response.status === 401) {
      clearAuthSession();
      dispatchNotice(API_NOTICE_UNAUTHORIZED, {
        message: detail ?? "登录已失效，请重新登录。",
        status: 401,
      });
      throw new ApiError(detail ?? "Unauthorized", 401, detail);
    }

    const message = detail ?? `Request failed: ${response.status}`;
    dispatchNotice(API_NOTICE_ERROR, { message, status: response.status });
    throw new ApiError(message, response.status, detail);
  }

  const payload = (await response.json()) as ApiEnvelope<T>;
  return payload.data;
}

export async function apiGet<T>(path: string): Promise<T> {
  return request<T>(path);
}

export async function apiPost<T, B>(path: string, body: B): Promise<T> {
  return request<T>(path, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function apiPut<T, B>(path: string, body: B): Promise<T> {
  return request<T>(path, {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export async function apiDelete<T>(path: string): Promise<T> {
  return request<T>(path, { method: "DELETE" });
}

/** SSE event shapes emitted by POST /api/chat/stream. */
export type ChatStreamEvent<T> =
  | { type: "node"; name: string; duration_ms?: number }
  | { type: "answer_start" }
  | { type: "answer_delta"; text: string }
  | { type: "answer_replace"; text: string }
  | { type: "done"; data: T }
  | { type: "error"; message: string; action?: string };

export type StreamHandlers<T> = {
  onEvent?: (event: ChatStreamEvent<T>) => void;
  onDone?: (data: T) => void;
  onError?: (message: string) => void;
};

/**
 * Stream a chat turn over SSE (POST /api/chat/stream). Parses `data: {json}`
 * blocks and dispatches per-event callbacks: node progress, answer_start,
 * answer_delta (typewriter tokens), answer_replace (reset buffer to final),
 * done (persisted payload), error.
 */
export async function streamChat<T = unknown>(
  body: Record<string, unknown>,
  handlers: StreamHandlers<T>,
  options: { signal?: AbortSignal } = {},
): Promise<void> {
  if (!hasAuthToken()) {
    dispatchNotice(API_NOTICE_UNAUTHORIZED, {
      message: "未登录或登录信息丢失，请先登录。",
      status: 401,
    });
    throw new ApiError("Missing auth token", 401, "missing_token");
  }

  const headers = new Headers({ "Content-Type": "application/json" });
  for (const [key, value] of Object.entries(buildAuthHeader())) {
    headers.set(key, value);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      cache: "no-store",
      signal: options.signal,
    });
  } catch (networkError) {
    if (networkError instanceof DOMException && networkError.name === "AbortError") {
      throw networkError;
    }
    const fetchMessage =
      networkError instanceof Error
        ? `网络异常 / Network error: ${networkError.message}`
        : "网络异常 / Network error";
    dispatchNotice(API_NOTICE_ERROR, { message: fetchMessage });
    throw new ApiError(fetchMessage, 0, "network_error");
  }

  if (!response.ok || !response.body) {
    let detail: string | null = null;
    try {
      const payload = (await response.json()) as { detail?: string; message?: string };
      detail = payload.detail ?? payload.message ?? null;
    } catch {
      detail = null;
    }
    if (response.status === 401) {
      clearAuthSession();
      dispatchNotice(API_NOTICE_UNAUTHORIZED, {
        message: detail ?? "登录已失效，请重新登录。",
        status: 401,
      });
      throw new ApiError(detail ?? "Unauthorized", 401, detail);
    }
    const message = detail ?? `Request failed: ${response.status}`;
    dispatchNotice(API_NOTICE_ERROR, { message, status: response.status });
    throw new ApiError(message, response.status, detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let terminated = false; // set true once a terminal event (done/error) arrives
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      let sep: number;
      while ((sep = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        const dataLine = block
          .split("\n")
          .find((line) => line.startsWith("data:"));
        if (!dataLine) {
          continue;
        }
        const jsonText = dataLine.slice(5).trim();
        if (!jsonText) {
          continue;
        }
        let event: ChatStreamEvent<T>;
        try {
          event = JSON.parse(jsonText) as ChatStreamEvent<T>;
        } catch {
          continue;
        }
        handlers.onEvent?.(event);
        if (event.type === "done") {
          terminated = true;
          handlers.onDone?.(event.data);
        } else if (event.type === "error") {
          terminated = true;
          handlers.onError?.(event.message);
        }
      }
    }
    // Connection closed before a terminal event (proxy timeout, server crash,
    // network drop): guarantee the caller gets an error so streaming UI clears.
    if (!terminated) {
      handlers.onError?.("连接在完成前被关闭 / stream closed before completion");
    }
  } finally {
    reader.releaseLock();
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function isUnauthorizedError(error: unknown): error is ApiError {
  return isApiError(error) && error.status === 401;
}

export { API_BASE_URL };
