import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MessageProvider } from "@/components/message";
import { ChatWorkspace } from "./chat-workspace";

const { apiGetMock, apiPostMock, streamChatMock, hasAuthTokenMock, replaceMock } = vi.hoisted(() => ({
  apiGetMock: vi.fn(),
  apiPostMock: vi.fn(),
  streamChatMock: vi.fn(),
  hasAuthTokenMock: vi.fn(),
  replaceMock: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  apiGet: apiGetMock,
  apiPost: apiPostMock,
  streamChat: streamChatMock,
  isUnauthorizedError: (error: unknown) =>
    error instanceof Error && error.name === "ApiError",
}));

vi.mock("@/lib/auth", () => ({
  hasAuthToken: hasAuthTokenMock,
}));

vi.mock("@/lib/recent-sessions", () => ({
  readRecentSessions: vi.fn(() => []),
  writeRecentSession: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: replaceMock,
  }),
  useSearchParams: () => ({
    get: () => null,
  }),
}));

describe("ChatWorkspace", () => {
  beforeEach(() => {
    apiGetMock.mockReset();
    apiPostMock.mockReset();
    streamChatMock.mockReset();
    hasAuthTokenMock.mockReset();
    replaceMock.mockReset();
    apiGetMock.mockResolvedValue({ items: [] });
    hasAuthTokenMock.mockReturnValue(true);
  });

  it("sends chat message and submits feedback for the latest response", async () => {
    const user = userEvent.setup();
    const chatResponse = {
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
    };
    // Streaming chat: invoke onDone with the final payload.
    streamChatMock.mockImplementation(async (_body, handlers) => {
      handlers?.onDone?.(chatResponse);
    });
    // Feedback still goes through apiPost.
    apiPostMock.mockResolvedValueOnce({ id: "feedback-1" });

    render(
      <MessageProvider>
        <ChatWorkspace />
      </MessageProvider>,
);

    await user.type(screen.getByPlaceholderText(/输入客户问题/), "优惠券退款怎么算？");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText("根据《退款规则》，优惠券使用后退款按实付金额返还。")).toBeInTheDocument();
    expect(screen.getAllByText("退款规则").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/接近候选/).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "有帮助" }));

    await waitFor(() => {
      expect(apiPostMock).toHaveBeenNthCalledWith(1, "/api/feedback", {
        session_id: "session-1",
        response_log_id: "resp-1",
        feedback_type: "helpful",
        comment: null,
      });
    });
    expect(screen.getByText("反馈已记录。")).toBeInTheDocument();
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

    render(
      <MessageProvider>
        <ChatWorkspace />
      </MessageProvider>,
);

    expect(await screen.findByText("之前咨询过退款问题")).toBeInTheDocument();
    expect(screen.getByText("状态 active · 4 条消息")).toBeInTheDocument();
  });

  it("redirects to login before posting when auth token is missing", async () => {
    const user = userEvent.setup();
    hasAuthTokenMock.mockReturnValue(false);

    render(
      <MessageProvider>
        <ChatWorkspace />
      </MessageProvider>,
    );

    await user.type(screen.getByPlaceholderText(/输入客户问题/), "帮我查下售后进度");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login");
    });
    expect(apiPostMock).not.toHaveBeenCalled();
    expect(streamChatMock).not.toHaveBeenCalled();
    expect(screen.getByPlaceholderText(/输入客户问题/)).toHaveValue("帮我查下售后进度");
  });
});
