"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, useTransition } from "react";

import { apiGet, apiPost, isUnauthorizedError, streamChat } from "@/lib/api";
import { demoScenarios } from "@/lib/demo-scenarios";
import { describeNodeOutcome } from "@/lib/trace-node";
import { useMessage } from "@/components/message";
import { hasAuthToken } from "@/lib/auth";
import {
  readRecentSessions,
  writeRecentSession,
  type RecentSession,
} from "@/lib/recent-sessions";
import type {
  ChatResponse,
  ChatSessionDetail,
  ChatSessionListResponse,
  CitationItem,
  TraceDetail,
  TraceNode,
} from "@/lib/types";

type Message = {
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  statusText?: string;
  meta?: {
    action: string;
    confidence: number;
    citations: CitationItem[];
    sessionId: string | null;
    responseLogId: string | null;
    traceSummary: ChatResponse["trace_summary"];
    handoffTicket?: ChatResponse["handoff_ticket"];
  };
};

type FeedbackType = "helpful" | "unhelpful" | "needs_fix";
type HistorySession = {
  sessionId: string;
  preview: string;
  updatedAt: string;
  status?: string | null;
  messageCount?: number | null;
};

const actionLabel: Record<string, string> = {
  reply: "直接回复 / Reply",
  clarify: "补充信息 / Clarify",
  handoff: "转人工 / Handoff",
};

const intentLabel: Record<string, string> = {
  product: "商品咨询 / Product",
  policy: "规则政策 / Policy",
  campaign: "活动优惠 / Campaign",
  sop: "标准流程 / SOP",
  transaction: "交易服务 / Transaction",
  unknown: "未知 / Unknown",
};

const riskLabel: Record<string, string> = {
  low: "低风险 / Low",
  medium: "中风险 / Medium",
  high: "高风险 / High",
};

const confidenceLabel: Record<string, string> = {
  high: "高 / High",
  medium: "中 / Medium",
  low: "低 / Low",
};

const categoryLabel: Record<string, string> = {
  product: "商品 / Product",
  policy: "政策 / Policy",
  campaign: "活动 / Campaign",
  sop: "流程 / SOP",
};

const nodeLabel: Record<string, string> = {
  context: "上下文构建 / Context",
  understand: "意图理解 / Understand",
  router: "意图路由 / Router",
  skill_router: "技能路由 / Skill Router",
  route_check: "路由校验 / Route Check",
  decision: "决策分流 / Decision",
  tool_planner: "工具规划 / Tool Planner",
  tool_executor: "工具执行 / Tool Executor",
  retrieval: "知识检索 / Retrieval",
  evidence: "证据评估 / Evidence",
  answer_check: "答案对齐 / Answer Check",
  response: "回复生成 / Response",
  synthesize: "组织回复 / Synthesize",
  guardrail: "风控 / Guardrail",
};

export function ChatWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialSessionId = searchParams.get("sessionId") ?? "";
  const [message, setMessage] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [historySessions, setHistorySessions] = useState<HistorySession[]>([]);
  const [trace, setTrace] = useState<TraceDetail | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [feedbackState, setFeedbackState] = useState<Record<string, FeedbackType>>({});
  const [isPending, startTransition] = useTransition();
  const notify = useMessage();
  const autoLoadedSessionRef = useRef<string | null>(null);
  const streamAbortRef = useRef<AbortController | null>(null);

  const latestAssistant = [...messages].reverse().find((item) => item.role === "assistant");
  const latestAssistantMeta = latestAssistant?.meta ?? null;
  const latestResponseLogId = latestAssistantMeta?.responseLogId ?? null;
  const featuredScenarios = demoScenarios.filter((scenario) =>
    ["DQ001", "DQ003", "DQ005"].includes(scenario.id),
  );

  const copyText = useCallback((key: string, text: string) => {
    if (!text) return;
    const done = () => {
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey((current) => (current === key ? null : current)), 1500);
    };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }, []);

  const fetchTrace = useCallback(async (nextSessionId: string) => {
    try {
      const traceResponse = await apiGet<TraceDetail>(`/api/traces/${nextSessionId}`);
      setTrace(
        traceResponse && traceResponse.response && traceResponse.retrieval
          ? traceResponse
          : null,
      );
    } catch {
      setTrace(null);
    }
  }, []);

  const loadSessionHistory = useCallback(async () => {
    try {
      const response = await apiGet<ChatSessionListResponse>("/api/chat?limit=20");
      setHistorySessions((current) =>
        mergeHistorySessions(
          response.items.map(mapServerSessionToHistory),
          current,
        ),
      );
    } catch {
      // History is additive UI; keep local fallback when the server list is unavailable.
    }
  }, []);

  const loadSession = useCallback((nextSessionId: string) => {
    startTransition(async () => {
      try {
        const [sessionResponse, traceResponse] = await Promise.all([
          apiGet<ChatSessionDetail>(`/api/chat/${nextSessionId}`),
          apiGet<TraceDetail>(`/api/traces/${nextSessionId}`).catch(() => null),
        ]);

        setSessionId(sessionResponse.session_id);
        setTrace(
          traceResponse && traceResponse.response && traceResponse.retrieval
            ? traceResponse
            : null,
        );

        const restoredMessages = sessionResponse.messages.map((item) => ({
          role: item.role === "assistant" ? "assistant" : "user",
          content: item.content,
        })) as Message[];

        if (traceResponse) {
          const lastAssistantIndex = [...restoredMessages]
            .map((item, index) => ({ item, index }))
            .reverse()
            .find(({ item }) => item.role === "assistant")?.index;

          if (lastAssistantIndex !== undefined) {
            restoredMessages[lastAssistantIndex] = {
              ...restoredMessages[lastAssistantIndex],
              meta: buildMetaFromTrace(traceResponse, sessionResponse.session_id),
            };
          }
        }

        setMessages(restoredMessages);
        rememberSession(
          sessionResponse.session_id,
          sessionResponse.messages.at(-1)?.content ?? "已恢复会话",
        );
        void loadSessionHistory();
        notify.success("历史会话已恢复，可以继续追问。");
      } catch (error) {
        if (isUnauthorizedError(error)) {
          return;
        }
        notify.error("恢复会话失败，请检查会话 ID，或确认后端是否正在运行。");
      }
    });
  }, [loadSessionHistory, notify]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setHistorySessions((current) =>
        mergeHistorySessions(readRecentSessions().map(mapRecentSessionToHistory), current),
      );
      void loadSessionHistory();
    }, 0);

    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [loadSessionHistory]);

  useEffect(() => {
    if (!initialSessionId || autoLoadedSessionRef.current === initialSessionId) {
      return;
    }

    autoLoadedSessionRef.current = initialSessionId;
    loadSession(initialSessionId);
  }, [initialSessionId, loadSession]);

  function rememberSession(nextSessionId: string, preview: string) {
    const nextSession = {
      sessionId: nextSessionId,
      preview,
      updatedAt: new Date().toISOString(),
    };

    writeRecentSession(nextSession);
    setHistorySessions((current) =>
      mergeHistorySessions([mapRecentSessionToHistory(nextSession)], current),
    );
  }

  function buildMetaFromTrace(sessionTrace: TraceDetail, activeSessionId: string) {
    return {
      action: sessionTrace.response.action ?? "reply",
      confidence: sessionTrace.response.confidence,
      citations: sessionTrace.retrieval.hits.slice(0, 2).map((hit) => ({
        document_id: activeSessionId,
        chunk_id: hit.chunk_id,
        title: hit.title,
        category: hit.category ?? "knowledge",
        match_reason: hit.match_reason ?? [],
      })),
      sessionId: activeSessionId,
      responseLogId: sessionTrace.response_log_id,
      traceSummary: {
        intent: sessionTrace.intent ?? "unknown",
        retrieval_confidence: sessionTrace.retrieval.confidence,
        confidence_level: sessionTrace.retrieval.confidence_level ?? "low",
        hit_count: sessionTrace.retrieval.hit_count ?? sessionTrace.retrieval.hits.length,
        has_conflict: sessionTrace.retrieval.has_conflict ?? false,
        risk_level: sessionTrace.response.risk_level ?? "low",
      },
    } satisfies NonNullable<Message["meta"]>;
  }

  function sendMessage(nextMessage: string) {
    const trimmed = nextMessage.trim();
    if (!trimmed) {
      return;
    }

    if (!hasAuthToken()) {
      notify.warn("当前未登录，无法发起对话，请先登录工作台。");
      router.replace("/login");
      return;
    }

    setMessage("");
    // Push the user message + a placeholder streaming assistant bubble whose
    // content grows token-by-token as answer_delta events arrive.
    setMessages((current) => [
      ...current,
      { role: "user", content: trimmed },
      { role: "assistant", content: "", streaming: true },
    ]);

    const patchLast = (
      patch: Partial<Message> | ((prev: Message) => Partial<Message>),
    ) => {
      setMessages((current) => {
        if (current.length === 0) {
          return current;
        }
        const lastIndex = current.length - 1;
        const last = current[lastIndex];
        const delta = typeof patch === "function" ? patch(last) : patch;
        const next = current.slice();
        next[lastIndex] = { ...last, ...delta };
        return next;
      });
    };

    startTransition(async () => {
      // Abort any still-running previous stream so its deltas don't bleed
      // into the new assistant bubble.
      streamAbortRef.current?.abort();
      const controller = new AbortController();
      streamAbortRef.current = controller;

      try {
        await streamChat<ChatResponse>(
          { session_id: sessionId, channel: "web", message: trimmed },
          {
            onEvent: (event) => {
              if (event.type === "node") {
                patchLast({ statusText: nodeLabel[event.name] ?? event.name });
              } else if (event.type === "answer_delta") {
                patchLast((prev) => ({
                  content: (prev.content ?? "") + event.text,
                  statusText: undefined,
                }));
              } else if (event.type === "answer_replace") {
                // guardrail override or mid-stream fallback: reset the buffer.
                patchLast({ content: event.text, statusText: undefined });
              }
            },
            onDone: (response) => {
              setSessionId(response.session_id);
              if (response.session_id) {
                rememberSession(response.session_id, trimmed);
                void loadSessionHistory();
                void fetchTrace(response.session_id);
              }
              patchLast({
                content: response.answer,
                streaming: false,
                statusText: undefined,
                meta: {
                  action: response.action,
                  confidence: response.confidence,
                  citations: response.citations,
                  sessionId: response.session_id,
                  responseLogId: response.response_log_id,
                  traceSummary: response.trace_summary,
                  handoffTicket: response.handoff_ticket ?? null,
                },
              });
              notify.info(buildStatusNote(response));
            },
            onError: (errorMessage) => {
              patchLast({ streaming: false, statusText: undefined });
              notify.error(
                errorMessage || "当前无法连接后端，请启动 FastAPI 服务后重试。",
              );
            },
          },
          { signal: controller.signal },
        );
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          // Superseded by a newer send / session switch — leave silently.
          return;
        }
        if (isUnauthorizedError(error)) {
          return;
        }
        patchLast({ streaming: false, statusText: undefined });
        notify.error("当前无法连接后端，请启动 FastAPI 服务后重试。");
      } finally {
        // Guarantee the streaming flag clears even if no terminal event fired
        // (defense-in-depth alongside streamChat's own terminal guarantee).
        patchLast((prev) =>
          prev.streaming ? { streaming: false, statusText: undefined } : {},
        );
        if (streamAbortRef.current === controller) {
          streamAbortRef.current = null;
        }
      }
    });
  }

  function startNewConversation() {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
    setSessionId(null);
    setMessages([]);
    setTrace(null);
    setMessage("");
  }

  function submitFeedback(
    responseLogId: string,
    activeSessionId: string,
    feedbackType: FeedbackType,
  ) {
    startTransition(async () => {
      try {
        await apiPost<{ id: string }, Record<string, string | null>>("/api/feedback", {
          session_id: activeSessionId,
          response_log_id: responseLogId,
          feedback_type: feedbackType,
          comment: null,
        });
        setFeedbackState((current) => ({ ...current, [responseLogId]: feedbackType }));
        notify.success("反馈已记录。");
      } catch (error) {
        if (isUnauthorizedError(error)) {
          return;
        }
        notify.error("反馈提交失败，请确认后端服务正常后重试。");
      }
    });
  }

  return (
    <div className="grid h-full w-full grid-cols-1 gap-3 xl:min-h-0 xl:grid-cols-[minmax(12rem,0.4fr)_minmax(0,1.6fr)_minmax(18rem,0.85fr)] xl:overflow-hidden">
      {/* 左栏：历史会话 */}
      <aside className="app-glass min-w-0 rounded-2xl p-4 xl:flex xl:h-full xl:min-h-0 xl:flex-col xl:overflow-hidden">
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-cyan-300/40 pb-3">
          <div>
            <p className="font-mono text-[0.625rem] uppercase tracking-[0.22em] text-cyan-300/70">
              ◇ History
            </p>
            <h3 className="mt-1 text-base font-semibold text-slate-100">历史会话</h3>
          </div>
          <button
            type="button"
            onClick={startNewConversation}
            className="app-btn-primary inline-flex min-h-9 items-center justify-center rounded-full px-3 text-xs font-medium"
          >
            新对话
          </button>
        </div>

        <div className="mt-3 min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
          {historySessions.length > 0 ? (
            historySessions.map((item) => {
              const active = item.sessionId === sessionId;
              return (
                <div
                  key={item.sessionId}
                  className={`rounded-xl border px-3 py-3 transition ${
                    active
                      ? "border-cyan-400/50 bg-cyan-400/10 shadow-[0_0_18px_rgba(34,211,238,0.22)]"
                      : "border-slate-300/25 bg-slate-700/50 hover:border-cyan-400/30 hover:bg-slate-700/40"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => loadSession(item.sessionId)}
                    className="flex w-full flex-col items-start text-left"
                  >
                    <span className="line-clamp-2 text-sm leading-6 text-slate-200">
                      {item.preview}
                    </span>
                    <span className="mt-2 font-mono text-[0.6875rem] text-slate-400">
                      {formatRecentTime(item.updatedAt)}
                    </span>
                    <span className="mt-1 text-[0.6875rem] text-slate-400">
                      {buildHistoryMeta(item)}
                    </span>
                    <span className="mt-1.5 flex w-full items-center gap-1.5">
                      <span className="min-w-0 flex-1 break-all font-mono text-[0.65rem] text-slate-500">
                        {item.sessionId}
                      </span>
                    </span>
                  </button>
                  <div className="mt-1.5 flex justify-end">
                    <CopyButton
                      label="会话ID"
                      value={item.sessionId}
                      copied={copiedKey === `hist-${item.sessionId}`}
                      onClick={() => copyText(`hist-${item.sessionId}`, item.sessionId)}
                    />
                  </div>
                </div>
              );
            })
          ) : (
            <p className="px-1 text-sm leading-6 text-slate-400">
              完成第一次对话后，这里会显示历史会话。
            </p>
          )}
        </div>
      </aside>

      {/* 中栏：对话工作区 */}
      <section className="min-w-0 xl:h-full xl:min-h-0">
        <div className="app-glass flex h-full min-h-[40rem] flex-col rounded-2xl xl:overflow-hidden">
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-cyan-300/40 px-4 py-2">
            <div className="min-w-0">
              <h2 className="truncate text-sm font-semibold text-slate-100">
                客服 Copilot 对话台
              </h2>
            </div>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              <span className="inline-flex min-h-7 max-w-full items-center gap-1.5 rounded-full border border-slate-300/30 bg-slate-700/65 py-1 pl-2.5 pr-1.5 font-mono text-[0.7rem] text-slate-300">
                <span className="break-all">
                  {sessionId ?? "待创建"}
                </span>
                {sessionId ? (
                  <CopyButton
                    label="会话ID"
                    value={sessionId}
                    copied={copiedKey === "header"}
                    onClick={() => copyText("header", sessionId)}
                  />
                ) : null}
              </span>
              <span className="inline-flex min-h-7 items-center rounded-full border border-cyan-400/40 bg-cyan-400/15 px-2.5 text-[0.7rem] text-cyan-200">
                {latestAssistantMeta
                  ? `动作：${actionLabel[latestAssistantMeta.action] ?? latestAssistantMeta.action}`
                  : "等待首轮回复"}
              </span>
            </div>
          </div>

          <div className="mt-1 flex min-h-0 flex-1 flex-col gap-2.5 overflow-y-auto px-3 pb-2">
            {messages.length === 0 ? (
              <div className="flex flex-1 items-center justify-center rounded-2xl border border-dashed border-slate-400/40 bg-[radial-gradient(circle_at_top,rgba(34,211,238,0.08),transparent_45%),rgba(15,23,42,0.4)] p-6 text-center">
                <div className="max-w-lg space-y-3">
                  <div className="inline-flex rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 font-mono text-[0.6875rem] font-medium text-cyan-200">
                    等待首轮对话
                  </div>
                  <p className="text-lg font-semibold text-slate-100">从一个真实客服问题开始</p>
                  <p className="text-sm leading-6 text-slate-400">
                    例如退款规则、商品差异、优惠叠加或售后纠纷。回复生成后，右侧会同步这轮对话的 trace。
                  </p>
                  <div className="flex flex-wrap justify-center gap-2 pt-1">
                    {featuredScenarios.map((scenario) => (
                      <button
                        key={`${scenario.id}-empty`}
                        type="button"
                        onClick={() => sendMessage(scenario.prompt)}
                        className="rounded-full border border-slate-300/30 bg-slate-700/65 px-3 py-2 text-xs text-slate-300 transition hover:border-cyan-400/40 hover:bg-cyan-400/10 hover:text-cyan-100"
                      >
                        {scenario.title}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              messages.map((item, index) => {
                const isUser = item.role === "user";
                return (
                  <div
                    key={`${item.role}-${index}`}
                    className={`flex w-full items-start gap-2.5 ${isUser ? "flex-row-reverse" : "flex-row"}`}
                  >
                    <Avatar role={item.role} />
                    <div className={`flex min-w-0 max-w-[85%] flex-col ${isUser ? "items-end" : "items-start"}`}>
                      <div className="mb-1 flex items-center gap-2">
                        <span className="text-[0.7rem] font-medium text-slate-300">
                          {isUser ? "客户" : "Copilot"}
                        </span>
                        {item.meta ? (
                          <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-2 py-0.5 font-mono text-[0.625rem] text-cyan-200">
                            {actionLabel[item.meta.action] ?? item.meta.action}
                          </span>
                        ) : null}
                      </div>

                      <div
                        className={`rounded-2xl px-3.5 py-2.5 text-sm leading-6 ${
                          isUser
                            ? "rounded-tr-sm bg-gradient-to-br from-cyan-500 to-indigo-500 text-slate-950 shadow-[0_8px_24px_rgba(34,211,238,0.24)]"
                            : "app-glass rounded-tl-sm text-slate-100"
                        }`}
                      >
                        <p className="whitespace-pre-wrap break-words">
                          {item.streaming && !item.content && item.statusText ? (
                            <span className="text-cyan-300/80">
                              {item.statusText}
                              <span className="ml-1 inline-block animate-pulse">·</span>
                              <span className="ml-1">思考中 / Thinking</span>
                            </span>
                          ) : (
                            <>
                              {item.content}
                              {item.streaming && (
                                <span className="ml-0.5 inline-block h-4 w-[2px] animate-pulse bg-cyan-300 align-middle" />
                              )}
                            </>
                          )}
                        </p>
                      </div>

                      {item.meta?.citations.length ? (
                        <div className="mt-2 w-full rounded-xl border border-slate-300/25 bg-slate-800/80 px-3 py-2.5">
                          <p className="font-mono text-[0.625rem] uppercase tracking-[0.2em] text-cyan-300/80">
                            本轮引用 · {item.meta.citations.length} 条
                          </p>
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            {item.meta.citations.map((citation) => (
                              <div
                                key={`${citation.chunk_id}-${citation.title}`}
                                className="rounded-lg border border-slate-300/25 bg-slate-700/65 px-2.5 py-1.5 text-xs text-slate-300"
                              >
                                <p className="font-medium text-slate-200">{citation.title}</p>
                              </div>
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          <form
            className="shrink-0 border-t border-cyan-300/40 bg-slate-950/60 px-3 pb-2 pt-2"
            onSubmit={(event) => {
              event.preventDefault();
              sendMessage(message);
            }}
          >
            {messages.length === 0 ? (
              <div className="mb-1.5 flex gap-1.5 overflow-x-auto pb-1">
                {featuredScenarios.map((scenario) => (
                  <button
                    key={`${scenario.id}-composer`}
                    type="button"
                    onClick={() => sendMessage(scenario.prompt)}
                    className="shrink-0 rounded-full border border-slate-300/30 bg-slate-700/65 px-2.5 py-1 text-[0.7rem] text-slate-300 transition hover:border-cyan-400/40 hover:bg-cyan-400/10 hover:text-cyan-100"
                  >
                    {scenario.title}
                  </button>
                ))}
              </div>
            ) : null}

            <div className="flex items-end gap-2 rounded-xl border border-cyan-300/45 bg-slate-900/70 p-1.5 shadow-[0_8px_28px_rgba(2,8,23,0.4)] focus-within:border-cyan-400/60 focus-within:shadow-[0_0_22px_rgba(34,211,238,0.18)]">
              <textarea
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    sendMessage(message);
                  }
                }}
                rows={1}
                placeholder="输入客户问题…（Enter 发送 / Shift+Enter 换行）"
                className="max-h-32 min-h-[2.25rem] flex-1 resize-none rounded-lg bg-transparent px-2 py-1.5 text-sm leading-6 text-slate-100 outline-none placeholder:text-slate-400"
              />
              <button
                type="submit"
                disabled={isPending}
                className="app-btn-primary h-9 shrink-0 rounded-lg px-4 text-sm font-medium disabled:cursor-not-allowed disabled:border-slate-600 disabled:bg-slate-700 disabled:text-slate-400 disabled:shadow-none"
              >
                {isPending ? "思考中…" : "发送"}
              </button>
            </div>
          </form>
        </div>
      </section>

      {/* 右栏：当前对话 Trace */}
      <aside className="app-glass min-w-0 rounded-2xl p-4 text-slate-200 xl:flex xl:h-full xl:min-h-0 xl:flex-col xl:overflow-hidden">
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-cyan-300/40 pb-3">
          <div>
            <p className="font-mono text-[0.625rem] uppercase tracking-[0.22em] text-cyan-300/70">
              ◇ Trace
            </p>
            <h3 className="mt-1 text-base font-semibold text-slate-100">本轮链路追踪</h3>
          </div>
          <Link
            href={sessionId ? `/trace?sessionId=${sessionId}` : "/trace"}
            className="app-btn-secondary inline-flex min-h-9 items-center justify-center rounded-full px-3 text-xs font-medium"
          >
            详情
          </Link>
        </div>

        <div className="mt-3 min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
          {trace ? (
            <>
              <div className="grid grid-cols-2 gap-2">
                <MiniStat
                  label="动作 / Action"
                  value={actionLabel[trace.response.action ?? ""] ?? trace.response.action ?? "-"}
                />
                <MiniStat
                  label="置信 / Confidence"
                  value={
                    confidenceLabel[trace.response.confidence_level ?? ""] ??
                    trace.response.confidence_level ??
                    `${Math.round((trace.response.confidence ?? 0) * 100)}%`
                  }
                />
                <MiniStat
                  label="意图 / Intent"
                  value={intentLabel[trace.intent ?? ""] ?? trace.intent ?? "-"}
                />
                <MiniStat
                  label="风险 / Risk"
                  value={riskLabel[trace.response.risk_level ?? ""] ?? trace.response.risk_level ?? "-"}
                />
              </div>

              {trace.response.decision_reason ? (
                <div className="rounded-xl border border-slate-300/25 bg-slate-800/80 px-3 py-3">
                  <p className="font-mono text-[0.6875rem] uppercase tracking-[0.2em] text-cyan-300/70">
                    决策原因 / Decision Reason
                  </p>
                  <p className="mt-2 text-sm leading-6 text-slate-300">
                    {trace.response.decision_reason}
                  </p>
                </div>
              ) : null}

              <div>
                <p className="font-mono text-[0.6875rem] uppercase tracking-[0.2em] text-cyan-300/70">
                  检索 / Retrieval（命中 {trace.retrieval.hit_count ?? trace.retrieval.hits.length} 条
                  {trace.retrieval.has_conflict ? " · 存在冲突 / Conflict" : ""}）
                </p>
                <div className="mt-2 space-y-2">
                  {trace.retrieval.hits.slice(0, 3).map((hit) => (
                    <div
                      key={hit.chunk_id}
                      className="rounded-lg border border-slate-300/25 bg-slate-700/60 px-3 py-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="truncate text-sm font-medium text-slate-200">{hit.title}</p>
                        <span className="shrink-0 font-mono text-[0.6875rem] text-slate-400">
                          {categoryLabel[hit.category ?? ""] ?? hit.category}
                        </span>
                      </div>
                      <p className="mt-1 font-mono text-[0.6875rem] text-cyan-300/70">
                        score {hit.score}
                      </p>
                    </div>
                  ))}
                  {trace.retrieval.hits.length === 0 ? (
                    <p className="text-xs text-slate-400">本轮无检索命中 / No hits this turn.</p>
                  ) : null}
                </div>
              </div>

              <div>
                <p className="font-mono text-[0.6875rem] uppercase tracking-[0.2em] text-cyan-300/70">
                  节点时间线 / Node Timeline
                </p>
                <ol className="mt-2 space-y-1.5">
                  {trace.nodes.map((node, index) => (
                    <TraceNodeRow key={`${node.node_name}-${index}`} node={node} />
                  ))}
                </ol>
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-400/40 bg-slate-800/70 p-4 text-sm leading-6 text-slate-400">
              发送第一条消息后，这里会展示本轮的路由、检索、决策和节点时间线 / After the first message, the route, retrieval, decision and node timeline for this turn will appear here.
            </div>
          )}

          {latestResponseLogId && sessionId ? (
            <div className="flex flex-wrap gap-2">
              <FeedbackButton
                label="有帮助"
                active={feedbackState[latestResponseLogId] === "helpful"}
                onClick={() => submitFeedback(latestResponseLogId, sessionId, "helpful")}
              />
              <FeedbackButton
                label="没帮助"
                active={feedbackState[latestResponseLogId] === "unhelpful"}
                onClick={() => submitFeedback(latestResponseLogId, sessionId, "unhelpful")}
              />
              <FeedbackButton
                label="需修正"
                active={feedbackState[latestResponseLogId] === "needs_fix"}
                onClick={() => submitFeedback(latestResponseLogId, sessionId, "needs_fix")}
              />
            </div>
          ) : null}

          {latestAssistantMeta?.handoffTicket ? (
            <div className="rounded-xl border border-amber-400/40 bg-amber-400/10 p-3">
              <p className="font-mono text-[0.6875rem] uppercase tracking-[0.2em] text-amber-300">
                已生成工单 / Ticket Created
              </p>
              <p className="mt-2 text-sm leading-6 text-amber-100">
                工单 {latestAssistantMeta.handoffTicket.ticket_id}，优先级{" "}
                {latestAssistantMeta.handoffTicket.priority}，状态{" "}
                {latestAssistantMeta.handoffTicket.status}。
              </p>
            </div>
          ) : null}
        </div>
      </aside>
    </div>
  );
}

function buildStatusNote(response: ChatResponse) {
  if (response.trace_summary.has_conflict) {
    return "本轮命中了多个接近候选，系统已降置信度，建议结合 trace 复核引用依据。";
  }

  if (response.action === "handoff") {
    return "这轮问题被判定为需要人工介入。";
  }

  if (response.action === "clarify") {
    return "这轮问题知识命中不足，建议继续补充订单状态、商品型号或诉求细节。";
  }

  return "本轮回复已生成，可在右侧查看完整 trace。";
}

function formatRecentTime(value: string) {
  return new Date(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function mapRecentSessionToHistory(session: RecentSession): HistorySession {
  return {
    sessionId: session.sessionId,
    preview: session.preview,
    updatedAt: session.updatedAt,
  };
}

function mapServerSessionToHistory(session: ChatSessionListResponse["items"][number]): HistorySession {
  return {
    sessionId: session.session_id,
    preview: session.summary?.trim() || "未命名会话",
    updatedAt: session.updated_at,
    status: session.status,
    messageCount: session.message_count,
  };
}

function mergeHistorySessions(
  incoming: HistorySession[],
  existing: HistorySession[],
): HistorySession[] {
  const items = new Map<string, HistorySession>();

  for (const item of [...incoming, ...existing]) {
    if (!items.has(item.sessionId)) {
      items.set(item.sessionId, item);
    }
  }

  return [...items.values()].sort(
    (left, right) => new Date(right.updatedAt).getTime() - new Date(left.updatedAt).getTime(),
  );
}

function buildHistoryMeta(item: HistorySession) {
  const parts: string[] = [];

  if (item.status) {
    parts.push(`状态 ${item.status}`);
  }
  if (item.messageCount !== undefined && item.messageCount !== null) {
    parts.push(`${item.messageCount} 条消息`);
  }

  return parts.join(" · ") || "本地缓存会话";
}

function fallbackCopy(text: string, done: () => void) {
  try {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    document.execCommand("copy");
    document.body.removeChild(textarea);
    done();
  } catch {
    /* ignore */
  }
}

function CopyButton({
  label,
  value,
  copied,
  onClick,
}: {
  label: string;
  value: string;
  copied: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!value}
      title={copied ? "已复制" : `复制${label}`}
      className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md border text-[0.65rem] transition disabled:cursor-not-allowed disabled:opacity-30 ${
        copied
          ? "border-emerald-400/50 bg-emerald-400/15 text-emerald-200"
          : "border-slate-400/30 bg-slate-800/60 text-slate-400 hover:border-cyan-400/50 hover:text-cyan-200"
      }`}
      aria-label={`复制${label}`}
    >
      {copied ? "✓" : "⧉"}
    </button>
  );
}

function Avatar({ role }: { role: "user" | "assistant" }) {
  const isUser = role === "user";
  return (
    <div
      className={`flex h-8 w-8 shrink-0 select-none items-center justify-center rounded-full text-xs font-bold ${
        isUser
          ? "bg-gradient-to-br from-slate-600 to-slate-700 text-slate-200 ring-1 ring-slate-400/30"
          : "bg-gradient-to-br from-cyan-400 to-indigo-500 text-slate-950 shadow-[0_0_14px_rgba(34,211,238,0.4)]"
      }`}
      aria-hidden
    >
      {isUser ? "我" : "AI"}
    </div>
  );
}

function TraceNodeRow({ node }: { node: TraceNode }) {
  const failed = node.status && node.status !== "success";
  const outcome = describeNodeOutcome(node);
  return (
    <li className="rounded-lg border border-slate-300/25 bg-slate-700/50 px-3 py-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className={`h-2 w-2 shrink-0 rounded-full ${
              failed
                ? "bg-red-400 shadow-[0_0_8px_rgba(248,113,113,0.7)]"
                : "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]"
            }`}
          />
          <span className="truncate text-sm text-slate-200">
            {nodeLabel[node.node_name] ?? node.node_name}
          </span>
        </div>
        <span className="shrink-0 font-mono text-[0.6875rem] text-cyan-300/70">
          {node.duration_ms != null ? `${node.duration_ms}ms` : "-"}
        </span>
      </div>
      <p className="mt-1.5 text-[0.75rem] leading-5 text-slate-400">
        <span className="font-mono text-cyan-300/60">输出 / Output：</span>
        {outcome}
      </p>
    </li>
  );
}

function FeedbackButton({
  label,
  active,
  onClick,
}: {
  label: string;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`min-h-9 rounded-full px-3 text-xs font-medium transition ${
        active
          ? "border border-cyan-400 bg-cyan-400/25 text-cyan-100 shadow-[0_0_16px_rgba(34,211,238,0.3)]"
          : "border border-slate-300/30 bg-slate-700/60 text-slate-400 hover:border-cyan-400/40 hover:bg-cyan-400/10 hover:text-cyan-200"
      }`}
    >
      {label}
    </button>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-300/25 bg-slate-700/50 px-3 py-2.5">
      <p className="font-mono text-[0.625rem] uppercase tracking-[0.2em] text-cyan-300/70">
        {label}
      </p>
      <p className="mt-1 text-sm font-semibold text-slate-100">{value}</p>
    </div>
  );
}
