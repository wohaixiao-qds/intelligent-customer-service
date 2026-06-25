import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChatWorkspace } from "./chat-workspace";

const { apiGetMock, apiPostMock } = vi.hoisted(() => ({
  apiGetMock: vi.fn(),
  apiPostMock: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  apiGet: apiGetMock,
  apiPost: apiPostMock,
}));

vi.mock("@/lib/recent-sessions", () => ({
  readRecentSessions: vi.fn(() => []),
  writeRecentSession: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => ({
    get: () => null,
  }),
}));

describe("ChatWorkspace", () => {
  beforeEach(() => {
    apiGetMock.mockReset();
    apiPostMock.mockReset();
    apiGetMock.mockResolvedValue({ items: [] });
  });

  it("sends chat message and submits feedback for the latest response", async () => {
    const user = userEvent.setup();
    apiPostMock
      .mockResolvedValueOnce({
        session_id: "session-1",
        response_log_id: "resp-1",
        answer: "根据《退款规则》，优惠券使用后退款按实付金额返还。",
        confidence: 0.91,
        action: "reply",
        citations: [
          {
            document_id: "doc-1",
            chunk_id: "chunk-1",
            title: "退款规则",
            category: "policy",
            match_reason: ["关键词命中: 退款"],
          },
        ],
        trace_summary: {
          intent: "policy",
          retrieval_confidence: 0.87,
          confidence_level: "high",
          hit_count: 1,
          has_conflict: true,
          risk_level: "low",
        },
        handoff_ticket: null,
        created_at: "2026-06-24T10:00:00Z",
      })
      .mockResolvedValueOnce({ id: "feedback-1" });

    render(<ChatWorkspace />);

    await user.type(screen.getByPlaceholderText("请输入客户问题..."), "优惠券退款怎么算？");
    await user.click(screen.getByRole("button", { name: "发送给智能体" }));

    expect(await screen.findByText("根据《退款规则》，优惠券使用后退款按实付金额返还。")).toBeInTheDocument();
    expect(screen.getAllByText("退款规则").length).toBeGreaterThan(0);
    expect(screen.getAllByText("关键词命中: 退款").length).toBeGreaterThan(0);
    expect(screen.getByText("检索冲突提示")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "有帮助" }));

    await waitFor(() => {
      expect(apiPostMock).toHaveBeenNthCalledWith(2, "/api/feedback", {
        session_id: "session-1",
        response_log_id: "resp-1",
        feedback_type: "helpful",
        comment: null,
      });
    });
    expect(screen.getByText("反馈已记录，可继续追问或切到追踪页查看这轮链路。")).toBeInTheDocument();
  });

  it("renders server-backed chat history when available", async () => {
    apiGetMock.mockResolvedValueOnce({
      items: [
        {
          session_id: "session-history-1",
          status: "active",
          channel: "web",
          user_id: "user-1",
          summary: "之前咨询过退款问题",
          message_count: 4,
          created_at: "2026-06-24T09:55:00Z",
          updated_at: "2026-06-24T10:05:00Z",
        },
      ],
    });

    render(<ChatWorkspace />);

    expect(await screen.findByText("之前咨询过退款问题")).toBeInTheDocument();
    expect(screen.getByText("状态 active · 4 条消息")).toBeInTheDocument();
  });
});
