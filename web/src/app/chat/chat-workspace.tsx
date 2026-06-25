"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, useTransition } from "react";

import { apiGet, apiPost, isUnauthorizedError } from "@/lib/api";
import { demoScenarios } from "@/lib/demo-scenarios";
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
} from "@/lib/types";

type Message = {
  role: "user" | "assistant";
  content: string;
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
type SidePanel = "scenarios" | "session" | "citations" | "history";
type HistorySession = {
  sessionId: string;
  preview: string;
  updatedAt: string;
  status?: string | null;
  messageCount?: number | null;
};

const actionLabel: Record<string, string> = {
  reply: "直接回复",
  clarify: "补充信息",
  handoff: "转人工",
};

const intentLabel: Record<string, string> = {
  product: "商品咨询",
  policy: "规则政策",
  campaign: "活动优惠",
  sop: "标准流程",
  transaction: "交易服务",
  unknown: "未知",
};

const riskLabel: Record<string, string> = {
  low: "低风险",
  medium: "中风险",
  high: "高风险",
};

const categoryLabel: Record<string, string> = {
  product: "商品",
  policy: "政策",
  campaign: "活动",
  sop: "流程",
};

export function ChatWorkspace() {
  const searchParams = useSearchParams();
  const initialSessionId = searchParams.get("sessionId") ?? "";
  const [message, setMessage] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [historySessions, setHistorySessions] = useState<HistorySession[]>(() =>
    mergeHistorySessions([], readRecentSessions().map(mapRecentSessionToHistory)),
  );
  const [sidePanel, setSidePanel] = useState<SidePanel>("history");
  const [error, setError] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [feedbackState, setFeedbackState] = useState<Record<string, FeedbackType>>({});
  const [isPending, startTransition] = useTransition();
  const autoLoadedSessionRef = useRef<string | null>(null);

  const latestAssistant = [...messages].reverse().find((item) => item.role === "assistant");
  const latestAssistantMeta = latestAssistant?.meta ?? null;
  const latestResponseLogId = latestAssistantMeta?.responseLogId ?? null;
  const latestUser = [...messages].reverse().find((item) => item.role === "user");
  const userTurns = messages.filter((item) => item.role === "user").length;
  const assistantTurns = messages.filter((item) => item.role === "assistant").length;
  const turnCount = messages.length;
  const featuredScenarios = demoScenarios.filter((scenario) =>
    ["DQ001", "DQ003", "DQ005"].includes(scenario.id),
  );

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
    setError(null);
    setStatusNote(null);

    startTransition(async () => {
      try {
        const [sessionResponse, traceResponse] = await Promise.all([
          apiGet<ChatSessionDetail>(`/api/chat/${nextSessionId}`),
          apiGet<TraceDetail>(`/api/traces/${nextSessionId}`).catch(() => null),
        ]);

        setSessionId(sessionResponse.session_id);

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
        setStatusNote("历史会话已恢复，你可以继续追问或直接跳去追踪页复盘。");
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "恢复会话失败，请检查会话 ID，或确认后端是否正在运行。",
        );
      }
    });
  }, [loadSessionHistory]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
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

    setError(null);
    setStatusNote(null);
    setMessage("");
    setMessages((current) => [...current, { role: "user", content: trimmed }]);

    startTransition(async () => {
      try {
        const response = await apiPost<ChatResponse, Record<string, unknown>>("/api/chat", {
          session_id: sessionId,
          channel: "web",
          message: trimmed,
        });

        setSessionId(response.session_id);
        if (response.session_id) {
          rememberSession(response.session_id, trimmed);
          void loadSessionHistory();
        }
        setMessages((current) => [
          ...current,
          {
            role: "assistant",
            content: response.answer,
            meta: {
              action: response.action,
              confidence: response.confidence,
              citations: response.citations,
              sessionId: response.session_id,
              responseLogId: response.response_log_id,
              traceSummary: response.trace_summary,
              handoffTicket: response.handoff_ticket ?? null,
            },
          },
        ]);
        setStatusNote(buildStatusNote(response));
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "当前无法连接后端，请启动 FastAPI 服务后重试。",
        );
      }
    });
  }

  function submitFeedback(
    responseLogId: string,
    activeSessionId: string,
    feedbackType: FeedbackType,
  ) {
    setError(null);
    setStatusNote(null);

    startTransition(async () => {
      try {
        await apiPost<{ id: string }, Record<string, string | null>>("/api/feedback", {
          session_id: activeSessionId,
          response_log_id: responseLogId,
          feedback_type: feedbackType,
          comment: null,
        });
        setFeedbackState((current) => ({ ...current, [responseLogId]: feedbackType }));
        setStatusNote("反馈已记录，可继续追问或切到追踪页查看这轮链路。");
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "反馈提交失败，请确认后端服务正常后重试。",
        );
      }
    });
  }

  return (
    <div className="grid grid-cols-1 gap-4 xl:h-full xl:min-h-0 xl:grid-cols-[minmax(0,1.9fr)_minmax(20rem,0.78fr)] xl:overflow-hidden">
      <section className="min-w-0 xl:h-full xl:min-h-0">
        <div className="rounded-[1.9rem] border border-stone-900/10 bg-white/80 p-3 shadow-[0_16px_44px_rgba(87,83,78,0.08)] backdrop-blur sm:p-4 xl:flex xl:h-full xl:min-h-0 xl:flex-col xl:overflow-hidden xl:px-4 xl:py-4">
          <div className="rounded-[1.2rem] border border-stone-900/10 bg-[linear-gradient(135deg,rgba(255,255,255,0.98),rgba(248,243,236,0.9))] p-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.7)]">
            <div className="flex flex-col gap-2.5">
              <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0">
                  <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
                    Agent Desk
                  </p>
                  <h2 className="mt-0.5 text-[1.65rem] font-semibold text-stone-950 xl:text-[1.5rem]">
                    客服 Copilot 对话台
                  </h2>
                  <p className="mt-0.5 max-w-2xl text-[0.875rem] leading-5 text-stone-600 xl:max-w-3xl">
                    左侧优先处理用户问题，右侧补充证据和协作信息。
                  </p>
                </div>

                <div className="flex flex-wrap gap-2 lg:max-w-[24rem] lg:justify-end">
                  <span className="inline-flex min-h-10 items-center rounded-full border border-stone-900/10 bg-white px-3.5 text-sm text-stone-700">
                    会话：{sessionId ? truncateSessionId(sessionId) : "待创建"}
                  </span>
                  <span className="inline-flex min-h-10 items-center rounded-full border border-amber-200 bg-amber-50 px-3.5 text-sm text-stone-700">
                    {latestAssistantMeta
                      ? `当前动作：${actionLabel[latestAssistantMeta.action] ?? latestAssistantMeta.action}`
                      : "等待首轮回复"}
                  </span>
                </div>
              </div>

            </div>
          </div>

          <div className="mt-2 flex min-h-[38rem] flex-col rounded-[1.5rem] border border-stone-900/10 bg-white p-3 shadow-[0_18px_42px_rgba(79,63,48,0.08)] sm:min-h-[42rem] sm:p-3.5 lg:min-h-[48rem] xl:min-h-0 xl:flex-1 xl:overflow-hidden">
            <div className="flex shrink-0 items-center justify-between gap-3 border-b border-stone-900/10 px-1 pb-2">
              <div>
                <p className="font-mono text-[0.625rem] uppercase tracking-[0.2em] text-stone-500">
                  Conversation
                </p>
                <p className="mt-0.5 text-[0.75rem] leading-4 text-stone-500">
                  用户问题与智能体最终口径
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-end gap-2">
                <div className="rounded-full border border-stone-900/10 bg-white/80 px-3 py-1 text-xs text-stone-600">
                  {messages.length > 0 ? `${messages.length} 条消息` : "等待首条消息"}
                </div>
                {sessionId ? (
                  <Link
                    href={`/trace?sessionId=${sessionId}`}
                    className="app-btn-secondary inline-flex min-h-9 items-center justify-center rounded-full px-3 text-xs font-medium"
                  >
                    查看追踪
                  </Link>
                ) : null}
              </div>
            </div>

            <div className="mt-2 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-1 pb-2">
              {messages.length === 0 ? (
                <div className="flex flex-1 items-center justify-center rounded-[1.5rem] border border-dashed border-stone-300 bg-[radial-gradient(circle_at_top,rgba(245,226,199,0.24),transparent_40%),#fcfaf7] p-6 text-center shadow-[inset_0_1px_0_rgba(255,255,255,0.7)]">
                  <div className="max-w-lg space-y-3">
                    <div className="inline-flex rounded-full border border-stone-900/10 bg-stone-50 px-3 py-1 text-[0.6875rem] font-medium text-stone-600">
                      等待首轮对话
                    </div>
                    <p className="text-lg font-semibold text-stone-900">从一个真实客服问题开始</p>
                    <p className="text-sm leading-6 text-stone-500">
                      例如退款规则、商品差异、优惠叠加或售后纠纷。回复生成后，右侧会同步出现证据、风险和建议动作。
                    </p>
                    <div className="flex flex-wrap justify-center gap-2 pt-1">
                      {featuredScenarios.map((scenario) => (
                        <button
                          key={`${scenario.id}-empty`}
                          type="button"
                          onClick={() => sendMessage(scenario.prompt)}
                          className="rounded-full border border-stone-900/10 bg-white px-3 py-2 text-xs text-stone-700 transition hover:border-stone-900/20 hover:bg-stone-50"
                        >
                          {scenario.title}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                messages.map((item, index) => (
                  <article
                    key={`${item.role}-${index}`}
                    className={`max-w-[96%] rounded-[1.55rem] px-4 py-3 text-sm leading-6 shadow-sm sm:px-5 sm:py-4 ${
                      item.role === "user"
                        ? "self-end bg-stone-950 text-stone-50 shadow-[0_14px_30px_rgba(23,19,17,0.18)]"
                        : "self-start border border-stone-900/10 bg-white text-stone-800"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-mono text-[0.6875rem] uppercase tracking-[0.2em] opacity-70">
                          {item.role === "user" ? "客户" : "Copilot"}
                        </p>
                        <p className="mt-1 text-xs opacity-65">
                          {item.role === "user" ? "用户输入" : "知识驱动回复"}
                        </p>
                      </div>
                      {item.meta ? (
                        <span className="rounded-full bg-stone-100 px-3 py-1 text-[0.6875rem] text-stone-700">
                          {actionLabel[item.meta.action] ?? item.meta.action}
                        </span>
                      ) : null}
                    </div>

                    <p className="mt-3 whitespace-pre-wrap">{item.content}</p>

                    {item.meta?.citations.length ? (
                      <div className="mt-4 rounded-[1.15rem] border border-stone-900/10 bg-stone-50 px-3 py-3">
                        <div className="flex items-center justify-between gap-3">
                          <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
                            本轮引用
                          </p>
                          <span className="text-[0.6875rem] text-stone-500">
                            {item.meta.citations.length} 条证据
                          </span>
                        </div>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {item.meta.citations.map((citation) => (
                            <div
                              key={`${citation.chunk_id}-${citation.title}`}
                              className="rounded-2xl border border-stone-900/10 bg-white px-3 py-2 text-xs text-stone-700"
                            >
                              <p className="font-medium text-stone-800">{citation.title}</p>
                              {citation.match_reason?.length ? (
                                <div className="mt-2 flex flex-wrap gap-1.5">
                                  {citation.match_reason.map((reason) => (
                                    <span
                                      key={`${citation.chunk_id}-${reason}`}
                                      className="rounded-full border border-stone-900/10 bg-stone-50 px-2 py-1 text-[0.6875rem] text-stone-600"
                                    >
                                      {reason}
                                    </span>
                                  ))}
                                </div>
                              ) : null}
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : null}
                  </article>
                ))
              )}
            </div>

            <form
              className="mt-1.5 shrink-0 border-t border-stone-900/10 bg-white pt-2.5"
              onSubmit={(event) => {
                event.preventDefault();
                sendMessage(message);
              }}
            >
              {messages.length === 0 ? (
                <div className="mb-1.5 flex gap-2 overflow-x-auto pb-1">
                  {featuredScenarios.map((scenario) => (
                    <button
                      key={`${scenario.id}-composer`}
                      type="button"
                      onClick={() => sendMessage(scenario.prompt)}
                      className="shrink-0 rounded-full border border-stone-900/10 bg-stone-50 px-3 py-1.5 text-[0.75rem] text-stone-700 transition hover:border-stone-900/20 hover:bg-white"
                    >
                      {scenario.title}
                    </button>
                  ))}
                </div>
              ) : null}

              <div className="rounded-[1.2rem] border border-stone-900/10 bg-white p-2.5 shadow-[0_10px_28px_rgba(79,63,48,0.06)]">
                <textarea
                  value={message}
                  onChange={(event) => setMessage(event.target.value)}
                  placeholder="输入客户问题，例如：优惠券和会员折扣可以叠加吗？"
                  className="min-h-12 max-h-24 w-full resize-y rounded-[1rem] bg-transparent px-2 py-1 text-base text-stone-900 outline-none"
                />

                <div className="flex flex-col gap-2 border-t border-stone-900/10 pt-2.5 sm:flex-row sm:items-center sm:justify-between">
                  <p className="text-[0.75rem] leading-4 text-stone-500">
                    {error ?? "优先输入完整用户诉求，系统会自动判断是直接回复、追问还是转人工。"}
                  </p>
                  <button
                    type="submit"
                    disabled={isPending}
                    className="app-btn-primary min-h-9 rounded-full px-4 text-sm font-medium disabled:cursor-not-allowed disabled:border-stone-300 disabled:bg-stone-300 disabled:text-stone-600 disabled:shadow-none"
                  >
                    {isPending ? "智能体思考中..." : "发送给智能体"}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      </section>

      <aside className="grid min-w-0 grid-cols-1 gap-4 xl:h-full xl:min-h-0">
        <section className="rounded-[1.85rem] border border-stone-900/10 bg-white/88 p-5 text-stone-900 shadow-[0_16px_44px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6 xl:flex xl:h-full xl:min-h-0 xl:flex-1 xl:flex-col xl:overflow-y-auto">
          <div className="flex shrink-0 flex-col gap-4 border-b border-stone-900/10 pb-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
                  Copilot Rail
                </p>
                <h3 className="mt-2 text-xl font-semibold text-stone-950">实时协作侧栏</h3>
                <p className="mt-2 text-sm leading-6 text-stone-600">
                  先看当前处置摘要，再向下切换剧本、状态、引用证据和历史恢复入口。
                </p>
              </div>
              <Link
                href={sessionId ? `/trace?sessionId=${sessionId}` : "/trace"}
                className="app-btn-secondary inline-flex min-h-11 items-center justify-center rounded-full px-4 text-sm font-medium"
              >
                进入追踪页
              </Link>
            </div>

            {latestAssistantMeta ? (
              <div className="rounded-[1.45rem] border border-stone-900/10 bg-[linear-gradient(135deg,rgba(250,247,241,0.98),rgba(243,236,226,0.92))] p-4">
                <div className="grid grid-cols-2 gap-2">
                  <MiniStat
                    label="动作"
                    value={actionLabel[latestAssistantMeta.action] ?? latestAssistantMeta.action}
                  />
                  <MiniStat
                    label="风险"
                    value={
                      riskLabel[latestAssistantMeta.traceSummary.risk_level] ??
                      latestAssistantMeta.traceSummary.risk_level
                    }
                  />
                  <MiniStat
                    label="意图"
                    value={
                      intentLabel[latestAssistantMeta.traceSummary.intent] ??
                      latestAssistantMeta.traceSummary.intent
                    }
                  />
                  <MiniStat
                    label="命中"
                    value={`${latestAssistantMeta.traceSummary.hit_count} 条`}
                  />
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2">
                  <MiniStat label="消息轮次" value={`${turnCount}`} />
                  <MiniStat label="客户提问" value={`${userTurns}`} />
                </div>

                <div className="mt-3 rounded-[1.15rem] border border-stone-900/10 bg-white/80 p-3">
                  <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
                    坐席建议
                  </p>
                  <p className="mt-2 text-sm leading-6 text-stone-700">
                    {buildNextActionHint(
                      latestAssistantMeta.action,
                      latestAssistantMeta.traceSummary.risk_level,
                      latestAssistantMeta.traceSummary.has_conflict ?? false,
                    )}
                  </p>
                </div>

                {latestResponseLogId && sessionId ? (
                  <div className="mt-3 flex flex-wrap gap-2">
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

                {latestAssistantMeta.handoffTicket ? (
                  <div className="mt-3 rounded-[1.15rem] border border-amber-200 bg-amber-50 p-3">
                    <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-amber-700">
                      已生成工单
                    </p>
                    <p className="mt-2 text-sm leading-6 text-amber-900">
                      工单 {latestAssistantMeta.handoffTicket.ticket_id}，优先级{" "}
                      {latestAssistantMeta.handoffTicket.priority}，状态{" "}
                      {latestAssistantMeta.handoffTicket.status}。
                    </p>
                  </div>
                ) : null}
              </div>
            ) : (
              <div className="rounded-[1.45rem] border border-dashed border-stone-300 bg-stone-50 p-4 text-sm leading-6 text-stone-600">
                {statusNote ?? "首次收到智能体回复后，这里会出现动作、风险和坐席建议。"}
              </div>
            )}

            <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
              <PanelTab
                label="演示剧本"
                active={sidePanel === "scenarios"}
                onClick={() => setSidePanel("scenarios")}
              />
              <PanelTab
                label="会话状态"
                active={sidePanel === "session"}
                onClick={() => setSidePanel("session")}
              />
              <PanelTab
                label="引用知识"
                active={sidePanel === "citations"}
                onClick={() => setSidePanel("citations")}
              />
              <PanelTab
                label="历史会话"
                active={sidePanel === "history"}
                onClick={() => setSidePanel("history")}
              />
            </div>
          </div>

          <div className="mt-4 xl:min-h-0 xl:flex-1">
            {sidePanel === "scenarios" ? (
              <div className="space-y-3">
                {demoScenarios.map((scenario) => (
                  <article
                    key={scenario.id}
                    className="rounded-[1.4rem] border border-stone-900/10 bg-stone-50 p-4"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-full bg-stone-950 px-3 py-1 text-xs font-medium text-stone-50">
                        {scenario.id}
                      </span>
                      <span className="rounded-full border border-stone-900/10 bg-white px-3 py-1 text-xs text-stone-600">
                        {actionLabel[scenario.expectedAction]}
                      </span>
                    </div>
                    <p className="mt-3 text-base font-semibold text-stone-950">{scenario.title}</p>
                    <p className="mt-2 text-sm leading-6 text-stone-600">{scenario.focus}</p>
                    <p className="mt-3 rounded-2xl bg-white px-3 py-3 text-sm leading-6 text-stone-700">
                      {scenario.prompt}
                    </p>
                    <button
                      type="button"
                      onClick={() => sendMessage(scenario.prompt)}
                      className="app-btn-primary mt-4 inline-flex min-h-11 items-center justify-center rounded-full px-4 text-sm font-medium"
                    >
                      直接发送这条问题
                    </button>
                  </article>
                ))}
              </div>
            ) : null}

            {sidePanel === "session" ? (
              <div className="space-y-3">
                <SessionRow label="会话 ID" value={sessionId ?? "尚未创建"} mono />
                <SessionRow label="客户问题数" value={`${userTurns}`} />
                <SessionRow label="智能体回复数" value={`${assistantTurns}`} />
                <SessionRow label="最近问题" value={latestUser?.content ?? "等待提问"} />
              </div>
            ) : null}

            {sidePanel === "citations" ? (
              latestAssistantMeta?.citations.length ? (
                <div className="space-y-2">
                  {latestAssistantMeta.citations.map((citation) => (
                    <div
                      key={`${citation.chunk_id}-${citation.title}-sidebar`}
                      className="rounded-2xl border border-stone-900/10 bg-stone-50 px-4 py-3"
                    >
                      <p className="text-sm font-medium text-stone-950">{citation.title}</p>
                      <p className="mt-2 text-xs text-stone-500">
                        {categoryLabel[citation.category] ?? citation.category ?? "知识片段"}
                      </p>
                      {citation.match_reason?.length ? (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {citation.match_reason.map((reason) => (
                            <span
                              key={`${citation.chunk_id}-${reason}-sidebar`}
                              className="rounded-full border border-stone-900/10 bg-white px-2 py-1 text-[0.6875rem] text-stone-600"
                            >
                              {reason}
                            </span>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm leading-6 text-stone-500">
                  当前轮次暂无显式引用，常见于需要补充信息的场景。
                </p>
              )
            ) : null}

            {sidePanel === "history" ? (
              <div className="space-y-2">
                {historySessions.length > 0 ? (
                  historySessions.map((item) => (
                    <div
                      key={item.sessionId}
                      className="rounded-2xl border border-stone-900/10 bg-stone-50 px-4 py-3"
                    >
                      <button
                        type="button"
                        onClick={() => loadSession(item.sessionId)}
                        className="flex min-h-11 w-full flex-col items-start text-left"
                      >
                        <span className="line-clamp-2 text-sm leading-6 text-stone-800">
                          {item.preview}
                        </span>
                        <span className="mt-2 font-mono text-[0.6875rem] text-stone-500">
                          {item.sessionId}
                        </span>
                        <span className="mt-1 text-xs text-stone-500">
                          {formatRecentTime(item.updatedAt)}
                        </span>
                        <span className="mt-2 text-xs text-stone-500">
                          {buildHistoryMeta(item)}
                        </span>
                      </button>
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Link
                          href={`/chat?sessionId=${item.sessionId}`}
                          className="app-btn-secondary inline-flex min-h-11 items-center justify-center rounded-full px-3 text-xs font-medium"
                        >
                          回到该会话
                        </Link>
                        <Link
                          href={`/trace?sessionId=${item.sessionId}`}
                          className="app-btn-primary inline-flex min-h-11 items-center justify-center rounded-full px-3 text-xs font-medium"
                        >
                          直接看追踪
                        </Link>
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-sm leading-6 text-stone-500">
                    完成第一次真实对话后，这里会显示当前账号的历史会话。
                  </p>
                )}
              </div>
            ) : null}
          </div>
        </section>
      </aside>
    </div>
  );
}

function buildStatusNote(response: ChatResponse) {
  if (response.trace_summary.has_conflict) {
    return "本轮命中了多个接近候选，系统已降置信度，建议结合追踪页复核引用依据。";
  }

  if (response.action === "handoff") {
    return "这轮问题被判定为需要人工介入，建议直接进入追踪页查看风控为什么接管。";
  }

  if (response.action === "clarify") {
    return "这轮问题知识命中不足，建议继续补充订单状态、商品型号或诉求细节。";
  }

  return "本轮回复已生成，可继续追问，也可以跳去追踪页拆解这次协作过程。";
}

function buildNextActionHint(action: string, riskLevel: string, hasConflict: boolean) {
  if (hasConflict) {
    return "检索结果存在接近候选，建议先复核引用证据，再决定是否直接答复用户。";
  }

  if (action === "handoff" || riskLevel === "high") {
    return "建议转人工处理，并要求补充订单、证据或纠纷细节。";
  }

  if (action === "clarify") {
    return "建议继续追问关键上下文，例如订单状态、商品型号、售后阶段。";
  }

  return "当前可以直接答复用户；如果需要演示智能体协作过程，可立即跳转追踪页。";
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

function truncateSessionId(value: string) {
  if (value.length <= 18) {
    return value;
  }

  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

function PanelTab({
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
      className={`min-h-11 rounded-full px-4 text-sm font-medium transition ${
        active
          ? "app-tab-active"
          : "app-tab-inactive hover:border-[rgba(186,101,53,0.32)] hover:bg-[#fffdf9]"
      }`}
    >
      {label}
    </button>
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
      className={`min-h-11 rounded-full px-4 text-sm font-medium transition ${
        active
          ? "border border-amber-300 bg-amber-200 text-stone-950"
          : "border border-stone-900/10 bg-white text-stone-700 hover:border-stone-900/20 hover:bg-stone-50"
      }`}
    >
      {label}
    </button>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-900/10 bg-white/82 px-3 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
        {label}
      </p>
      <p className="mt-2 text-sm font-semibold text-stone-950">{value}</p>
    </div>
  );
}

function SessionRow({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="rounded-2xl border border-stone-900/10 bg-stone-50 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
        {label}
      </p>
      <p
        className={`mt-2 text-sm leading-6 text-stone-900 ${
          mono ? "break-all font-mono text-[0.75rem]" : ""
        }`}
      >
        {value}
      </p>
    </div>
  );
}
