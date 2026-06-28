import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { TraceWorkspace } from "./trace-workspace";

const { apiGetMock } = vi.hoisted(() => ({
  apiGetMock: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  apiGet: apiGetMock,
}));

vi.mock("@/lib/recent-sessions", () => ({
  readRecentSessions: vi.fn(() => []),
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => ({
    get: (key: string) => (key === "sessionId" ? "session-trace-1" : null),
  }),
}));

describe("TraceWorkspace", () => {
  beforeEach(() => {
    apiGetMock.mockReset();
  });

  it("loads trace detail from session id in search params", async () => {
    apiGetMock.mockResolvedValueOnce({
      session_id: "session-trace-1",
      response_log_id: "resp-1",
      query: "优惠券退款怎么算",
      intent: "policy",
      tool_calls: [
        {
          tool_name: "query_refund",
          result_status: "success",
          error_code: null,
        },
      ],
      retrieval: {
        confidence: 0.82,
        confidence_level: "high",
        has_conflict: true,
        filters: {
          mode: "hybrid",
          domain_candidates: ["refund", "campaign"],
          knowledge_types: ["policy"],
          journey_stage: "refund",
          metadata_filters: {
            subdomain: "coupon_refund_allocation",
            risk_level: "low",
          },
        },
        recall_summary: {
          keyword_hit_count: 2,
          vector_hit_count: 2,
          merged_candidate_count: 3,
        },
        rerank_summary: {
          strategy: "weighted_hybrid",
          top_score_delta: 0.03,
        },
        hits: [
          {
            chunk_id: "chunk-1",
            title: "退款规则",
            category: "policy",
            score: 0.82,
            source_type: "hybrid",
            match_reason: ["关键词命中: 退款"],
          },
        ],
      },
      response: {
        confidence: 0.9,
        confidence_level: "high",
        action: "reply",
        risk_level: "low",
        risk_tags: [],
        draft_answer: "草稿答复",
        final_answer: "最终答复内容",
        suggested_next_action: "reply",
        scenario: "refund_progress",
        decision_reason: "已命中退款处理链路",
        evidence_status: "grounded",
        handoff_reason: null,
      },
      nodes: [
        {
          node_name: "retrieval",
          status: "success",
          duration_ms: 12,
          input_summary: {},
          output_summary: { retrieval_confidence: 0.82 },
          created_at: "2026-06-24T10:00:00Z",
        },
      ],
    });

    render(<TraceWorkspace />);

    expect(await screen.findByText("优惠券退款怎么算")).toBeInTheDocument();
    expect(screen.getByText("最终答复内容")).toBeInTheDocument();
    expect(screen.getByText("Top 1 · 退款规则")).toBeInTheDocument();
    expect(screen.getByText("存在接近候选")).toBeInTheDocument();
    expect(screen.getByText("混合召回")).toBeInTheDocument();
    expect(screen.getByText("退款进度查询")).toBeInTheDocument();
    expect(screen.getByText("退款单查询")).toBeInTheDocument();
    expect(screen.getByText("0.030")).toBeInTheDocument();
    expect(screen.getByText("冲突候选")).toBeInTheDocument();
    expect(screen.getByText("退款 / refund · 活动 / campaign")).toBeInTheDocument();
    expect(screen.getByText("规则 / policy")).toBeInTheDocument();
    expect(screen.getByText("退款 / refund")).toBeInTheDocument();
    expect(screen.getByText("2 条约束")).toBeInTheDocument();
    expect(screen.getByText("域: 退款 / refund")).toBeInTheDocument();
    expect(screen.getByText("类型: 规则 / policy")).toBeInTheDocument();
    expect(apiGetMock).toHaveBeenCalledWith("/api/traces/session-trace-1");
  });

  it("renders enterprise labels for account order lookup and correction nodes", async () => {
    apiGetMock.mockResolvedValueOnce({
      session_id: "session-trace-1",
      response_log_id: "resp-2",
      query: "帮我查一下我账号下有哪些未签收的订单",
      intent: "policy",
      tool_calls: [
        {
          tool_name: "query_account_orders",
          result_status: "success",
          error_code: null,
        },
      ],
      retrieval: {
        confidence: 0,
        confidence_level: "low",
        filters: {
          mode: "hybrid",
        },
        recall_summary: {},
        rerank_summary: {},
        hits: [],
      },
      response: {
        confidence: 0.93,
        confidence_level: "high",
        action: "reply",
        risk_level: "low",
        risk_tags: [],
        draft_answer: null,
        final_answer: "您账号下当前有 2 笔未签收订单。",
        suggested_next_action: "reply",
        scenario: "account_order_list_lookup",
        decision_reason: "已识别为账号级订单查询场景。",
        evidence_status: "grounded",
        handoff_reason: null,
      },
      nodes: [
        {
          node_name: "router",
          status: "success",
          duration_ms: 7,
          input_summary: {},
          output_summary: {
            intent: "transaction",
            scenario: "account_order_list_lookup",
            decision_reason:
              "识别为交易服务请求，路由到 account_order_list_lookup 场景；依据：命中订单主题、包含列表型表达。",
          },
          created_at: "2026-06-24T09:59:59Z",
        },
        {
          node_name: "route_check",
          status: "success",
          duration_ms: 8,
          input_summary: {},
          output_summary: {
            route_status: "valid",
            route_conflict_reason: null,
            route_signals: {
              detected_topics: ["order"],
              expected_topic: "order",
            },
          },
          created_at: "2026-06-24T10:00:00Z",
        },
        {
          node_name: "tool_planner",
          status: "success",
          duration_ms: 9,
          input_summary: {},
          output_summary: {
            tool_calls: [{ tool_name: "query_account_orders" }],
          },
          created_at: "2026-06-24T10:00:01Z",
        },
        {
          node_name: "answer_check",
          status: "success",
          duration_ms: 6,
          input_summary: {},
          output_summary: {
            answer_alignment: "aligned",
            answer_conflict_reason: null,
          },
          created_at: "2026-06-24T10:00:02Z",
        },
      ],
    });

    render(<TraceWorkspace />);

    expect(await screen.findByText("账号未签收订单查询")).toBeInTheDocument();
    expect(screen.getAllByText("账号订单列表查询").length).toBeGreaterThan(0);
    expect(screen.getAllByText("路由纠偏").length).toBeGreaterThan(0);
    expect(screen.getAllByText("答案对齐校验").length).toBeGreaterThan(0);
    expect(screen.getByText(/识别问题意图为 交易服务/)).toBeInTheDocument();
    expect(screen.getAllByText(/包含列表型表达/).length).toBeGreaterThan(0);
    expect(screen.getByText(/当前结果为 路由通过/)).toBeInTheDocument();
    expect(screen.getByText(/检测到主题 order/)).toBeInTheDocument();
    expect(screen.getByText(/当前结果为 答案对齐/)).toBeInTheDocument();
  });
});
