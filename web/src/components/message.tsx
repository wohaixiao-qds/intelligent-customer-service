"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

export type MessageTone = "info" | "success" | "warn" | "error";

type MessageItem = {
  id: number;
  tone: MessageTone;
  text: string;
};

type ShowOptions = {
  /** 自动隐藏时长（毫秒），默认 3000；传 0 表示不自动隐藏 */
  duration?: number;
};

type MessageApi = {
  show: (text: string, options?: ShowOptions & { tone?: MessageTone }) => number;
  info: (text: string, options?: ShowOptions) => number;
  success: (text: string, options?: ShowOptions) => number;
  warn: (text: string, options?: ShowOptions) => number;
  error: (text: string, options?: ShowOptions) => number;
  dismiss: (id: number) => void;
};

const MessageContext = createContext<MessageApi | null>(null);

const DEFAULT_DURATION = 3000;

const TONE_STYLES: Record<MessageTone, string> = {
  info: "border-cyan-400/50 bg-cyan-500/15 text-cyan-100",
  success: "border-emerald-400/50 bg-emerald-500/15 text-emerald-100",
  warn: "border-amber-400/50 bg-amber-500/15 text-amber-100",
  error: "border-red-400/50 bg-red-500/15 text-red-100",
};

const TONE_LABEL: Record<MessageTone, string> = {
  info: "Info",
  success: "Success",
  warn: "Notice",
  error: "Error",
};

/**
 * 全局提示框 Provider：
 * - 任意子组件通过 useMessage() 调用 show/success/error 等
 * - 默认 3 秒自动隐藏（可传 duration: 0 关闭）
 * - 支持手动 ✕ 关闭
 */
export function MessageProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<MessageItem[]>([]);
  const counterRef = useRef(0);
  const timersRef = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());

  const clearTimer = useCallback((id: number) => {
    const timer = timersRef.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timersRef.current.delete(id);
    }
  }, []);

  const dismiss = useCallback(
    (id: number) => {
      clearTimer(id);
      setItems((current) => current.filter((item) => item.id !== id));
    },
    [clearTimer],
  );

  const show = useCallback(
    (text: string, options?: ShowOptions & { tone?: MessageTone }) => {
      counterRef.current += 1;
      const id = counterRef.current;
      const tone = options?.tone ?? "info";
      const duration = options?.duration ?? DEFAULT_DURATION;

      setItems((current) => [...current, { id, tone, text }]);

      if (duration > 0) {
        const timer = setTimeout(() => dismiss(id), duration);
        timersRef.current.set(id, timer);
      }
      return id;
    },
    [dismiss],
  );

  const api = useMemo<MessageApi>(
    () => ({
      show,
      info: (text, options) => show(text, { ...options, tone: "info" }),
      success: (text, options) => show(text, { ...options, tone: "success" }),
      warn: (text, options) => show(text, { ...options, tone: "warn" }),
      error: (text, options) => show(text, { ...options, tone: "error" }),
      dismiss,
    }),
    [show, dismiss],
  );

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timer) => clearTimeout(timer));
      timers.clear();
    };
  }, []);

  return (
    <MessageContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 top-4 z-[120] flex flex-col items-center gap-2 px-4">
        {items.map((item) => (
          <div
            key={item.id}
            className={`pointer-events-auto flex w-full max-w-md items-start gap-3 rounded-2xl border px-4 py-3 text-sm shadow-[0_12px_40px_rgba(0,0,0,0.25)] backdrop-blur ${TONE_STYLES[item.tone]}`}
            role="status"
          >
            <span className="mt-0.5 shrink-0 font-mono text-[0.625rem] uppercase tracking-[0.2em] opacity-80">
              {TONE_LABEL[item.tone]}
            </span>
            <p className="flex-1 leading-6">{item.text}</p>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              className="shrink-0 font-mono text-xs text-current/70 transition hover:text-current"
              aria-label="关闭提示"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </MessageContext.Provider>
  );
}

export function useMessage(): MessageApi {
  const ctx = useContext(MessageContext);
  if (!ctx) {
    throw new Error("useMessage 必须在 <MessageProvider> 内部使用。");
  }
  return ctx;
}
