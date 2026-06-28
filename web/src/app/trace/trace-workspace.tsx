"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, useTransition } from "react";

import { apiGet, isUnauthorizedError } from "@/lib/api";
import { demoScenarios } from "@/lib/demo-scenarios";
import { readRecentSessions, type RecentSession } from "@/lib/recent-sessions";
import type { TraceDetail, TraceNode } from "@/lib/types";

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

const confidenceLabel: Record<string, string> = {
  low: "低置信",
  medium: "中置信",
  high: "高置信",
};

const actionLabel: Record<string, string> = {
  reply: "直接回复",
  clarify: "补充信息",
  handoff: "转人工",
};

const scenarioLabel: Record<string, string> = {
  refund_progress: "退款进度查询",
  order_tracking: "订单物流查询",
  account_order_list_lookup: "账号未签收订单查询",
  after_sales_apply: "售后申请",
  complaint_escalation: "投诉赔付升级",
  unknown_qa: "未知场景",
};

const toolLabel: Record<string, string> = {
  query_refund: "退款单查询",
  query_logistics: "订单物流查询",
  query_account_orders: "账号订单列表查询",
};

const toolStatusLabel: Record<string, string> = {
  success: "调用成功",
  failed: "调用失败",
  error: "调用失败",
  skipped: "未执行",
};

const routeStatusLabel: Record<string, string> = {
  valid: "路由通过",
  ambiguous: "主题冲突",
  inconsistent: "路由不一致",
};

const evidenceStatusLabel: Record<string, string> = {
  grounded: "证据充分",
  insufficient: "证据不足",
};

const answerAlignmentLabel: Record<string, string> = {
  aligned: "答案对齐",
  weak: "证据偏弱",
  off_topic: "证据跑题",
  not_applicable: "未适用",
};

const retrievalModeLabel: Record<string, string> = {
  keyword: "关键词召回",
  vector: "向量召回",
  hybrid: "混合召回",
};

const domainLabel: Record<string, string> = {
  product: "商品",
  campaign: "活动",
  payment: "支付",
  order: "订单",
  logistics: "物流",
  invoice: "发票",
  refund: "退款",
  after_sales: "售后",
  complaint: "投诉",
  account: "账户",
};

const knowledgeTypeLabel: Record<string, string> = {
  policy: "规则",
  sop: "流程",
  product_spec: "商品参数",
  faq: "FAQ",
  risk_rule: "风险规则",
  tool_guide: "工具指引",
  product: "商品",
  campaign: "活动",
};

const journeyStageLabel: Record<string, string> = {
  pre_purchase: "售前",
  payment: "支付",
  post_payment: "支付后",
  fulfillment: "履约",
  delivery: "配送",
  refund: "退款",
  after_sales: "售后",
  complaint: "投诉",
  account_service: "账户服务",
};

const nodeRegistry: Record<
  string,
  {
    agent: string;
    title: string;
    mission: string;
    accent: string;
    badge: string;
  }
> = {
  context: {
    agent: "Context Agent",
    title: "上下文整理",
    mission: "汇总最近消息、会话状态和槽位信息，形成本轮输入上下文。",
    accent: "from-[#d8cfb4] to-[#ae9f7c]",
    badge: "bg-stone-200 text-stone-950",
  },
  router: {
    agent: "Routing Agent",
    title: "路由与意图识别",
    mission: "识别 intent、scenario 和 category hint，决定后续处理方向。",
    accent: "from-[#f4cf92] to-[#e8b86b]",
    badge: "bg-amber-200 text-stone-950",
  },
  route_check: {
    agent: "Route Check",
    title: "路由纠偏",
    mission: "检查当前问题主题是否与既定场景一致，必要时阻断错误继承的上下文。",
    accent: "from-[#f1c9a9] to-[#db9468]",
    badge: "bg-orange-200 text-stone-950",
  },
  decision: {
    agent: "Decision Agent",
    title: "处置决策",
    mission: "判断当前应检索、调用工具、继续澄清还是直接转人工。",
    accent: "from-[#f5d8aa] to-[#d6ab63]",
    badge: "bg-yellow-200 text-stone-950",
  },
  tool_planner: {
    agent: "Tool Planner",
    title: "工具规划",
    mission: "根据 scenario 和已解析槽位，生成待调用工具及参数。",
    accent: "from-[#c9d6f2] to-[#94abd9]",
    badge: "bg-blue-200 text-stone-950",
  },
  tool_executor: {
    agent: "Tool Executor",
    title: "工具执行",
    mission: "执行实时查询工具，并把结果回填到状态中供后续决策使用。",
    accent: "from-[#badbe5] to-[#6da0b4]",
    badge: "bg-cyan-200 text-stone-950",
  },
  retrieval: {
    agent: "Retrieval Agent",
    title: "知识检索",
    mission: "从知识库中命中最相关的规则切片，并给出检索置信度。",
    accent: "from-[#c3d4b8] to-[#88a86c]",
    badge: "bg-lime-200 text-stone-950",
  },
  evidence: {
    agent: "Evidence Agent",
    title: "证据判断",
    mission: "判断当前命中的知识是否足以回答，必要时下调到澄清路径。",
    accent: "from-[#d3e4b1] to-[#93b25a]",
    badge: "bg-green-200 text-stone-950",
  },
  answer_check: {
    agent: "Answer Check",
    title: "答案对齐校验",
    mission: "核对证据主题与用户问题是否一致，避免检索命中但回答跑题。",
    accent: "from-[#d7d8ef] to-[#9597cc]",
    badge: "bg-violet-200 text-stone-950",
  },
  response: {
    agent: "Response Agent",
    title: "答复生成",
    mission: "综合 Top 命中文档，生成可交付给用户的候选回复。",
    accent: "from-[#bcd7e8] to-[#7ea7c1]",
    badge: "bg-sky-200 text-stone-950",
  },
  guardrail: {
    agent: "Guardrail Agent",
    title: "风控与处置",
    mission: "判断是否需要降置信度、打风险标签或转人工。",
    accent: "from-[#f3b6aa] to-[#db7d71]",
    badge: "bg-rose-200 text-stone-950",
  },
};

export function TraceWorkspace() {
  const searchParams = useSearchParams();
  const initialSessionId = searchParams.get("sessionId") ?? "";
  const [recentSessions, setRecentSessions] = useState<RecentSession[]>([]);
  const [sessionId, setSessionId] = useState(initialSessionId);
  const [trace, setTrace] = useState<TraceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();
  const autoLoadedSessionRef = useRef<string | null>(null);

  const loadTrace = useCallback((nextSessionId: string) => {
    const trimmed = nextSessionId.trim();
    startTransition(async () => {
      if (!trimmed) {
        setError("请输入会话 ID 以加载追踪数据。");
        return;
      }

      setError(null);
      try {
        const response = await apiGet<TraceDetail>(`/api/traces/${trimmed}`);
        setTrace(response);
      } catch (error) {
        setTrace(null);
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "追踪查询失败，请检查会话 ID，并确认后端是否正在运行。",
        );
      }
    });
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setRecentSessions(readRecentSessions());
    }, 0);

    return () => {
      window.clearTimeout(timeoutId);
    };
  }, []);

  useEffect(() => {
    const preferredSessionId = initialSessionId || recentSessions[0]?.sessionId || "";

    if (!preferredSessionId || autoLoadedSessionRef.current === preferredSessionId) {
      return;
    }

    autoLoadedSessionRef.current = preferredSessionId;
    setSessionId(preferredSessionId);
    loadTrace(preferredSessionId);
  }, [initialSessionId, recentSessions, loadTrace]);

  const draftChangedByGuardrail =
    Boolean(trace?.response.draft_answer) &&
    Boolean(trace?.response.final_answer) &&
    trace?.response.draft_answer !== trace?.response.final_answer;
  const toolCalls = trace?.tool_calls ?? [];
  const rerankSummary = trace?.retrieval.rerank_summary ?? {};
  const recallSummary = trace?.retrieval.recall_summary ?? {};
  const retrievalFilters = readRecord(trace?.retrieval.filters);
  const plannedDomains = readStringArray(retrievalFilters?.domain_candidates);
  const plannedKnowledgeTypes = readStringArray(retrievalFilters?.knowledge_types);
  const plannedJourneyStage = readString(retrievalFilters?.journey_stage);
  const plannedMetadataFilters = readRecord(retrievalFilters?.metadata_filters) ?? {};
  const topScoreDelta = readNumber(rerankSummary.top_score_delta);
  const retrievalMode = readString(trace?.retrieval.filters?.mode);
  const keywordHitCount = readNumber(recallSummary.keyword_hit_count);
  const vectorHitCount = readNumber(recallSummary.vector_hit_count);
  const mergedCandidateCount = readNumber(recallSummary.merged_candidate_count);

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.9fr_1.3fr]">
      <section className="space-y-4">
        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
            Trace Loader
          </p>
          <h2 className="mt-2 text-2xl font-semibold text-stone-950">多智能体协作回放</h2>
          <p className="mt-3 max-w-xl text-sm leading-6 text-stone-600">
            输入会话 ID 后，你可以按智能体角色查看这轮问答是如何被路由、检索、生成并风控的。
          </p>

          <form
            className="mt-5 space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              setSessionId(sessionId);
              loadTrace(sessionId);
            }}
          >
            <input
              value={sessionId}
              onChange={(event) => setSessionId(event.target.value)}
              placeholder="会话 ID"
              className="min-h-12 w-full rounded-full border border-stone-900/10 bg-stone-50 px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
            />
            <button
              type="submit"
              disabled={isPending}
              className="min-h-12 w-full rounded-full bg-stone-950 px-5 text-sm font-medium text-stone-50 transition hover:bg-stone-800 disabled:cursor-not-allowed disabled:bg-stone-400"
            >
              {isPending ? "正在加载追踪..." : "加载追踪"}
            </button>
          </form>

          <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <SummaryCard
              label="意图"
              value={trace?.intent ? (intentLabel[trace.intent] ?? trace.intent) : "--"}
            />
            <SummaryCard
              label="检索"
              value={trace ? `${Math.round(trace.retrieval.confidence * 100)}%` : "--"}
            />
            <SummaryCard
              label="命中数量"
              value={trace ? `${trace.retrieval.hit_count ?? trace.retrieval.hits.length}` : "--"}
            />
            <SummaryCard
              label="冲突状态"
              value={trace?.retrieval.has_conflict ? "存在冲突" : "--"}
            />
            <SummaryCard
              label="风险"
              value={
                trace?.response.risk_level
                  ? (riskLabel[trace.response.risk_level] ?? trace.response.risk_level)
                  : "--"
              }
            />
          </div>

          <p className="mt-4 text-sm text-stone-500">
            {error ?? "加载成功后，右侧会显示最终处置和每个 Agent 的输入输出。"}
          </p>
        </div>

        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
                Agent Roster
              </p>
              <p className="mt-2 text-sm leading-6 text-stone-600">
                这个 demo 将客服过程拆成可观测的多节点协作链路，方便展示路由、纠偏、检索、生成与风控如何串联工作。
              </p>
            </div>
            {trace?.session_id ? (
              <Link
                href={`/chat?sessionId=${trace.session_id}`}
                className="inline-flex min-h-11 items-center justify-center rounded-full border border-stone-900/10 bg-white px-4 text-sm font-medium text-stone-800 transition hover:border-stone-900/20"
              >
                返回该会话
              </Link>
            ) : null}
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {Object.entries(nodeRegistry).map(([key, value]) => {
              const active = trace?.nodes.some((node) => node.node_name === key);

              return (
                <div
                  key={key}
                  className={`rounded-[1.4rem] border p-4 ${
                    active ? "border-stone-950 bg-stone-950 text-stone-50" : "border-stone-900/10 bg-stone-50"
                  }`}
                >
                  <span
                    className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${
                      active ? "bg-stone-50 text-stone-950" : value.badge
                    }`}
                  >
                    {value.agent}
                  </span>
                  <h3 className="mt-3 text-lg font-semibold">{value.title}</h3>
                  <p className={`mt-2 text-sm leading-6 ${active ? "text-stone-300" : "text-stone-600"}`}>
                    {value.mission}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
            Quick Resume
          </p>
          <div className="mt-4 space-y-2">
            {recentSessions.length > 0 ? (
              recentSessions.map((item) => (
                <button
                  key={item.sessionId}
                  type="button"
                  onClick={() => {
                    setSessionId(item.sessionId);
                    loadTrace(item.sessionId);
                  }}
                  className="flex min-h-11 w-full flex-col items-start rounded-2xl border border-stone-900/10 bg-stone-50 px-4 py-3 text-left transition hover:border-stone-900/20 hover:bg-stone-100"
                >
                  <span className="line-clamp-2 text-sm leading-6 text-stone-800">
                    {item.preview}
                  </span>
                  <span className="mt-2 font-mono text-[0.6875rem] text-stone-500">
                    {item.sessionId}
                  </span>
                </button>
              ))
            ) : (
              <p className="text-sm leading-6 text-stone-500">
                完成第一次成功对话后，最近会话会显示在这里。
              </p>
            )}
          </div>
        </div>

        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
            演示观察点
          </p>
          <div className="mt-4 space-y-3">
            {demoScenarios.slice(0, 4).map((scenario) => (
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
                <p className="mt-3 text-sm font-semibold text-stone-950">{scenario.title}</p>
                <p className="mt-2 text-sm leading-6 text-stone-600">{scenario.traceTip}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="rounded-[1.75rem] border border-stone-900/10 bg-stone-950 p-5 text-stone-50 shadow-[0_12px_40px_rgba(28,25,23,0.2)] sm:p-6">
        <div className="flex flex-col gap-3 border-b border-stone-50/10 pb-4">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
            Collaboration Canvas
          </p>
          <h3 className="text-xl font-semibold text-stone-50">
            {trace?.query ?? "尚未加载追踪数据"}
          </h3>
          <p className="text-sm leading-6 text-stone-300">
            这里展示这轮问题在多智能体之间的流转过程，以及最终对用户的处置结果。
          </p>
        </div>

        {trace ? (
          <div className="mt-5 space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <TraceMetric
                label="最终动作"
                value={
                  trace.response.action
                    ? (actionLabel[trace.response.action] ?? trace.response.action)
                    : "--"
                }
              />
              <TraceMetric
                label="回复置信度"
                value={`${Math.round(trace.response.confidence * 100)}%`}
              />
              <TraceMetric
                label="置信等级"
                value={
                  confidenceLabel[trace.response.confidence_level ?? "low"] ??
                  (trace.response.confidence_level ?? "low")
                }
              />
              <TraceMetric
                label="风控改写"
                value={draftChangedByGuardrail ? "已改写" : "未改写"}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.1fr_0.9fr]">
              <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  最终答复
                </p>
                <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-stone-100">
                  {trace.response.final_answer ?? "暂无最终答复"}
                </p>

                {trace.response.draft_answer ? (
                  <div className="mt-4 rounded-2xl border border-stone-50/10 bg-stone-950/80 p-4">
                    <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
                      风控前候选答复
                    </p>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-stone-300">
                      {trace.response.draft_answer}
                    </p>
                  </div>
                ) : null}
              </div>

              <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  处置摘要
                </p>
                <div className="mt-3 space-y-3">
                  <DecisionRow
                    label="建议动作"
                    value={
                      trace.response.suggested_next_action
                        ? actionLabel[trace.response.suggested_next_action] ??
                          trace.response.suggested_next_action
                        : "--"
                    }
                  />
                  <DecisionRow
                    label="风险等级"
                    value={
                      trace.response.risk_level
                        ? riskLabel[trace.response.risk_level] ?? trace.response.risk_level
                        : "--"
                    }
                  />
                  <DecisionRow
                    label="命中意图"
                    value={trace.intent ? intentLabel[trace.intent] ?? trace.intent : "--"}
                  />
                  <DecisionRow
                    label="场景"
                    value={formatScenario(trace.response.scenario)}
                  />
                  <DecisionRow
                    label="决策原因"
                    value={trace.response.decision_reason ?? "--"}
                  />
                  <DecisionRow
                    label="证据状态"
                    value={formatEvidenceStatus(trace.response.evidence_status)}
                  />
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  {trace.response.risk_tags.length > 0 ? (
                    trace.response.risk_tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-full border border-rose-200/15 bg-rose-300/10 px-3 py-1 text-xs text-rose-200"
                      >
                        {tag}
                      </span>
                    ))
                  ) : (
                    <span className="rounded-full border border-emerald-200/15 bg-emerald-300/10 px-3 py-1 text-xs text-emerald-200">
                      no_risk_tags
                    </span>
                  )}
                </div>

                {trace.response.handoff_reason ? (
                  <div className="mt-4 rounded-2xl border border-rose-200/15 bg-rose-300/10 px-4 py-3 text-sm leading-6 text-rose-100">
                    转人工原因：{trace.response.handoff_reason}
                  </div>
                ) : null}
              </div>
            </div>

            <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
              <div className="flex items-center justify-between gap-3">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  工具调用
                </p>
                <span className="text-xs text-stone-400">{toolCalls.length} 次记录</span>
              </div>
              <div className="mt-4 space-y-2">
                {toolCalls.length > 0 ? (
                  toolCalls.map((toolCall) => (
                    <div
                      key={`${toolCall.tool_name}-${toolCall.result_status ?? "unknown"}`}
                      className="rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3"
                    >
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <p className="text-sm font-medium text-stone-100">
                          {formatToolName(toolCall.tool_name)}
                        </p>
                        <span className="text-xs text-stone-300">
                          {formatToolStatus(toolCall.result_status)}
                        </span>
                      </div>
                      {toolCall.error_code ? (
                        <p className="mt-2 text-xs text-rose-200">error: {toolCall.error_code}</p>
                      ) : null}
                    </div>
                  ))
                ) : (
                  <div className="rounded-2xl border border-dashed border-stone-50/15 bg-stone-950/70 px-4 py-3 text-sm text-stone-400">
                    本次运行没有记录到工具调用。
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  协作流程
                </p>
                <span className="text-xs text-stone-400">
                  {trace.nodes.length} 个节点按执行顺序展示
                </span>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-3 xl:grid-cols-4">
                {trace.nodes.map((node, index) => {
                  const descriptor = nodeRegistry[node.node_name] ?? {
                    agent: node.node_name,
                    title: node.node_name,
                    mission: "",
                    accent: "from-stone-500 to-stone-700",
                    badge: "bg-stone-200 text-stone-950",
                  };

                  return (
                    <article
                      key={`${node.node_name}-${node.created_at}`}
                      className="relative overflow-hidden rounded-[1.5rem] border border-stone-50/10 bg-stone-950/80 p-4"
                    >
                      <div
                        className={`absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r ${descriptor.accent}`}
                      />
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <span className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${descriptor.badge}`}>
                            {descriptor.agent}
                          </span>
                          <h4 className="mt-3 text-base font-semibold text-stone-50">
                            {descriptor.title}
                          </h4>
                        </div>
                        <span className="font-mono text-xs text-stone-400">
                          0{index + 1}
                        </span>
                      </div>

                      <p className="mt-3 text-sm leading-6 text-stone-300">
                        {describeNodeOutcome(node)}
                      </p>

                      <div className="mt-4 rounded-2xl border border-stone-50/10 bg-stone-900/80 px-3 py-2">
                        <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
                          执行结果
                        </p>
                        <p className="mt-2 text-sm text-stone-200">
                          {node.duration_ms ?? 0} ms · {node.status}
                        </p>
                      </div>
                    </article>
                  );
                })}
              </div>
            </div>

            <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                检索命中
              </p>
              <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
                <DecisionRow
                  label="改写后 Query"
                  value={trace.retrieval.normalized_query ?? "--"}
                />
                <DecisionRow
                  label="最终动作"
                  value={
                    trace.retrieval.final_action
                      ? actionLabel[trace.retrieval.final_action] ?? trace.retrieval.final_action
                      : "--"
                  }
                />
                <DecisionRow
                  label="检索等级"
                  value={
                    confidenceLabel[trace.retrieval.confidence_level ?? "low"] ??
                    (trace.retrieval.confidence_level ?? "low")
                  }
                />
                <DecisionRow
                  label="检索原因"
                  value={trace.retrieval.retrieval_reason ?? "--"}
                />
                <DecisionRow
                  label="结果冲突"
                  value={trace.retrieval.has_conflict ? "存在接近候选" : "无明显冲突"}
                />
              </div>
              {trace.retrieval.has_conflict ? (
                <div className="mt-4 rounded-2xl border border-amber-200/20 bg-amber-200/10 px-4 py-3 text-sm leading-6 text-amber-50">
                  Top 候选知识分数接近，系统已自动降低检索置信度。建议结合命中原因和分数拆解进一步复核。
                </div>
              ) : null}
              <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-4">
                <TraceMetric
                  label="召回模式"
                  value={retrievalMode ? retrievalModeLabel[retrievalMode] ?? retrievalMode : "--"}
                />
                <TraceMetric
                  label="候选总数"
                  value={mergedCandidateCount !== null ? `${mergedCandidateCount}` : "--"}
                />
                <TraceMetric
                  label="词面命中"
                  value={keywordHitCount !== null ? `${keywordHitCount}` : "--"}
                />
                <TraceMetric
                  label="语义命中"
                  value={vectorHitCount !== null ? `${vectorHitCount}` : "--"}
                />
              </div>
              <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-3">
                <TraceMetric
                  label="Top 分差"
                  value={topScoreDelta !== null ? topScoreDelta.toFixed(3) : "--"}
                />
                <TraceMetric
                  label="重排策略"
                  value={readString(rerankSummary.strategy) ?? "--"}
                />
                <TraceMetric
                  label="降置信原因"
                  value={trace.retrieval.has_conflict ? "候选接近" : "无"}
                />
              </div>
              <div className="mt-4 rounded-2xl border border-stone-50/10 bg-stone-950/70 p-4">
                <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
                  检索规划
                </p>
                <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
                  <DecisionRow
                    label="业务域候选"
                    value={formatMappedList(plannedDomains, domainLabel)}
                  />
                  <DecisionRow
                    label="知识类型"
                    value={formatMappedList(plannedKnowledgeTypes, knowledgeTypeLabel)}
                  />
                  <DecisionRow
                    label="旅程阶段"
                    value={formatMappedValue(plannedJourneyStage, journeyStageLabel)}
                  />
                  <DecisionRow
                    label="Metadata 条件"
                    value={
                      Object.keys(plannedMetadataFilters).length > 0
                        ? `${Object.keys(plannedMetadataFilters).length} 条约束`
                        : "--"
                    }
                  />
                </div>
                {plannedDomains.length > 0 || plannedKnowledgeTypes.length > 0 ? (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {plannedDomains.map((value) => (
                      <PlannerTag key={`domain-${value}`} label={`域: ${formatMappedValue(value, domainLabel)}`} />
                    ))}
                    {plannedKnowledgeTypes.map((value) => (
                      <PlannerTag
                        key={`type-${value}`}
                        label={`类型: ${formatMappedValue(value, knowledgeTypeLabel)}`}
                      />
                    ))}
                  </div>
                ) : null}
                {Object.keys(plannedMetadataFilters).length > 0 ? (
                  <div className="mt-4">
                    <JsonCard title="Metadata Filters" value={plannedMetadataFilters} compact />
                  </div>
                ) : null}
              </div>
              <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                <JsonCard title="Filter Summary" value={trace.retrieval.filters ?? {}} />
                <JsonCard title="Rerank Summary" value={trace.retrieval.rerank_summary ?? {}} />
              </div>
              <div className="mt-3">
                <JsonCard title="Recall Summary" value={trace.retrieval.recall_summary ?? {}} />
              </div>
              <div className="mt-3 space-y-2">
                {trace.retrieval.hits.length > 0 ? (
                  trace.retrieval.hits.map((hit, index) => (
                    <div
                      key={hit.chunk_id}
                      className="rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3"
                    >
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <div>
                          <p className="text-sm font-medium text-stone-100">
                            Top {index + 1} · {hit.title}
                          </p>
                          <p className="mt-1 text-xs text-stone-400">
                            召回方式: {formatRetrievalMode(hit.source_type)}
                            {hit.category ? ` · 分类: ${hit.category}` : ""}
                          </p>
                        </div>
                        <span className="font-mono text-xs text-stone-300">
                          {Math.round(hit.score * 100)}%
                        </span>
                      </div>
                      {hit.match_reason?.length ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {hit.match_reason.map((reason) => (
                            <span
                              key={`${hit.chunk_id}-${reason}`}
                              className="rounded-full border border-stone-50/10 bg-stone-900/70 px-3 py-1 text-xs text-stone-300"
                            >
                              {reason}
                            </span>
                          ))}
                        </div>
                      ) : null}
                      {trace.retrieval.has_conflict && index < 2 ? (
                        <div className="mt-3 inline-flex rounded-full border border-amber-200/20 bg-amber-200/10 px-3 py-1 text-xs text-amber-100">
                          冲突候选
                        </div>
                      ) : null}
                      {hit.score_breakdown ? (
                        <div className="mt-3">
                          <JsonCard title="Score Breakdown" value={hit.score_breakdown} compact />
                        </div>
                      ) : null}
                    </div>
                  ))
                ) : (
                  <div className="rounded-2xl border border-dashed border-stone-50/15 bg-stone-950/70 px-4 py-3 text-sm text-stone-400">
                    本次运行没有记录到检索命中。
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-3">
              {trace.nodes.map((node) => (
                <article
                  key={`${node.node_name}-io-${node.created_at}`}
                  className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4"
                >
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="font-mono text-xs uppercase tracking-[0.22em] text-stone-400">
                        {nodeRegistry[node.node_name]?.agent ?? node.node_name}
                      </p>
                      <p className="mt-1 text-sm text-stone-300">
                        {nodeRegistry[node.node_name]?.title ?? node.node_name} 输入输出
                      </p>
                    </div>
                  </div>
                  <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div>
                      <p className="mb-2 font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
                        Input
                      </p>
                      <pre className="overflow-x-auto rounded-2xl bg-stone-950/90 p-3 text-xs leading-5 text-stone-300">
                        {JSON.stringify(node.input_summary, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <p className="mb-2 font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
                        Output
                      </p>
                      <pre className="overflow-x-auto rounded-2xl bg-stone-950/90 p-3 text-xs leading-5 text-stone-300">
                        {JSON.stringify(node.output_summary, null, 2)}
                      </pre>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </div>
        ) : (
          <div className="mt-5 rounded-[1.5rem] border border-dashed border-stone-50/20 bg-stone-900/60 p-6 text-sm leading-6 text-stone-300">
            加载一个会话后，这里会展示路由、检索、答复和风控四个智能体的协作过程。
          </div>
        )}
      </section>
    </div>
  );
}

function describeNodeOutcome(node: TraceNode) {
  if (node.node_name === "context") {
    const stage = stringifyValue(node.output_summary.conversation_stage);
    return `整理当前对话上下文和槽位状态，当前会话阶段为 ${stage}。`;
  }

  if (node.node_name === "router") {
    const intent = formatIntent(readString(node.output_summary.intent));
    const scenario = formatScenario(readString(node.output_summary.scenario));
    const reason = readString(node.output_summary.decision_reason);
    return reason
      ? `识别问题意图为 ${intent}，并将本轮路由到 ${scenario}。${reason}`
      : `识别问题意图为 ${intent}，并将本轮路由到 ${scenario}。`;
  }

  if (node.node_name === "route_check") {
    const routeStatus = formatRouteStatus(readString(node.output_summary.route_status));
    const reason = readString(node.output_summary.route_conflict_reason);
    const routeSignals = readRecord(node.output_summary.route_signals);
    const detectedTopics = readStringArray(routeSignals?.detected_topics);
    const expectedTopic = readString(routeSignals?.expected_topic);
    const topicHint =
      detectedTopics.length > 0
        ? `检测到主题 ${detectedTopics.join(" / ")}${expectedTopic ? `，目标主题为 ${expectedTopic}` : ""}。`
        : null;
    return reason
      ? `校验路由与问题主题是否一致，当前结果为 ${routeStatus}。${topicHint ?? ""}${reason}`
      : `校验路由与问题主题是否一致，当前结果为 ${routeStatus}。${topicHint ?? ""}`;
  }

  if (node.node_name === "decision") {
    const nextAction = formatAction(readString(node.output_summary.next_action));
    const scenario = formatScenario(readString(node.output_summary.scenario));
    const reason = readString(node.output_summary.decision_reason);
    return reason
      ? `结合 ${scenario} 场景和当前上下文，决定下一步动作为 ${nextAction}。${reason}`
      : `结合 ${scenario} 场景和当前上下文，决定下一步动作为 ${nextAction}。`;
  }

  if (node.node_name === "tool_planner") {
    const toolNames = readToolNames(node.output_summary.tool_calls);
    if (toolNames.length > 0) {
      return `根据实时场景规划工具调用，本轮生成 ${toolNames.length} 个计划：${toolNames.join("、")}。`;
    }
    return "根据实时场景规划工具调用，本轮未生成需要执行的工具计划。";
  }

  if (node.node_name === "tool_executor") {
    const toolStatus = formatToolStatus(readString(node.output_summary.tool_status));
    const toolNames = readToolNames(node.output_summary.tool_results);
    if (toolNames.length > 0) {
      return `执行实时工具并回填结果，本轮已处理 ${toolNames.join("、")}，状态为 ${toolStatus}。`;
    }
    return `执行实时工具并回填结果，当前工具状态为 ${toolStatus}。`;
  }

  if (node.node_name === "retrieval") {
    const confidence = stringifyPercent(node.output_summary.retrieval_confidence);
    return `从知识库中召回候选规则，并给出 ${confidence} 的检索置信度。`;
  }

  if (node.node_name === "evidence") {
    const evidenceStatus = formatEvidenceStatus(readString(node.output_summary.evidence_status));
    return `判断当前证据是否足够支撑回答，证据状态为 ${evidenceStatus}。`;
  }

  if (node.node_name === "answer_check") {
    const alignment = formatAnswerAlignment(readString(node.output_summary.answer_alignment));
    const reason = readString(node.output_summary.answer_conflict_reason);
    return reason
      ? `校验证据与问题主题是否对齐，当前结果为 ${alignment}。${reason}`
      : `校验证据与问题主题是否对齐，当前结果为 ${alignment}。`;
  }

  if (node.node_name === "response") {
    const action = formatAction(readString(node.output_summary.action));
    return `基于命中文档生成候选答复，并建议当前动作是 ${action}。`;
  }

  if (node.node_name === "guardrail") {
    const riskLevel = formatRisk(readString(node.output_summary.risk_level));
    return `检查是否涉及敏感售后场景，最终将风险等级判定为 ${riskLevel}。`;
  }

  return "完成了一次工作流节点执行。";
}

function stringifyValue(value: unknown) {
  if (typeof value === "number") {
    return `${Math.round(value * 100)}%`;
  }

  if (typeof value === "string") {
    return value;
  }

  return "--";
}

function stringifyPercent(value: unknown) {
  return typeof value === "number" ? `${Math.round(value * 100)}%` : "--";
}

function readString(value: unknown) {
  return typeof value === "string" ? value : null;
}

function readNumber(value: unknown) {
  return typeof value === "number" ? value : null;
}

function readRecord(value: unknown) {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
}

function readStringArray(value: unknown) {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function formatIntent(value: string | null) {
  return value ? intentLabel[value] ?? value : "--";
}

function formatRisk(value: string | null) {
  return value ? riskLabel[value] ?? value : "--";
}

function formatAction(value: string | null) {
  return value ? actionLabel[value] ?? value : "--";
}

function formatScenario(value: string | null | undefined) {
  return value ? scenarioLabel[value] ?? value : "--";
}

function formatToolName(value: string | null | undefined) {
  return value ? toolLabel[value] ?? value : "--";
}

function formatToolStatus(value: string | null | undefined) {
  return value ? toolStatusLabel[value] ?? value : "unknown";
}

function formatRouteStatus(value: string | null) {
  return value ? routeStatusLabel[value] ?? value : "--";
}

function formatEvidenceStatus(value: string | null | undefined) {
  return value ? evidenceStatusLabel[value] ?? value : "--";
}

function formatAnswerAlignment(value: string | null) {
  return value ? answerAlignmentLabel[value] ?? value : "--";
}

function formatRetrievalMode(value: string | null | undefined) {
  return value ? retrievalModeLabel[value] ?? value : "unknown";
}

function formatMappedValue(
  value: string | null | undefined,
  registry: Record<string, string>,
) {
  if (!value) {
    return "--";
  }

  const label = registry[value];
  return label ? `${label} / ${value}` : value;
}

function formatMappedList(values: string[], registry: Record<string, string>) {
  return values.length > 0 ? values.map((value) => formatMappedValue(value, registry)).join(" · ") : "--";
}

function readToolNames(value: unknown) {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (typeof item !== "object" || item === null) {
        return null;
      }
      const toolName = "tool_name" in item ? item.tool_name : null;
      return typeof toolName === "string" ? formatToolName(toolName) : null;
    })
    .filter((item): item is string => Boolean(item));
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-900/10 bg-stone-100 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
        {label}
      </p>
      <p className="mt-2 text-base font-semibold text-stone-950">{value}</p>
    </div>
  );
}

function TraceMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-50/10 bg-stone-900/70 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
        {label}
      </p>
      <p className="mt-2 text-base font-semibold text-stone-50">{value}</p>
    </div>
  );
}

function DecisionRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-2 rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3">
      <span className="text-sm text-stone-400">{label}</span>
      <span className="text-sm font-medium leading-6 text-stone-100">{value}</span>
    </div>
  );
}

function PlannerTag({ label }: { label: string }) {
  return (
    <span className="rounded-full border border-stone-50/10 bg-stone-900/80 px-3 py-1 text-xs text-stone-200">
      {label}
    </span>
  );
}

function JsonCard({
  title,
  value,
  compact = false,
}: {
  title: string;
  value: Record<string, unknown>;
  compact?: boolean;
}) {
  return (
    <div className="rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
        {title}
      </p>
      <pre
        className={`mt-2 overflow-x-auto rounded-2xl bg-stone-950/90 p-3 text-xs leading-5 text-stone-300 ${
          compact ? "max-h-40" : ""
        }`}
      >
        {JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}
