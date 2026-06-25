import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { KnowledgeWorkspace } from "./knowledge-workspace";

const { apiGetMock, apiPostMock, apiPutMock } = vi.hoisted(() => ({
  apiGetMock: vi.fn(),
  apiPostMock: vi.fn(),
  apiPutMock: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  apiGet: apiGetMock,
  apiPost: apiPostMock,
  apiPut: apiPutMock,
}));

const createdDetail = {
  id: "doc-new",
  title: "618 大促退款补充规则",
  category: "policy",
  tags: ["退款", "活动"],
  source: "运营公告",
  source_ref: null,
  status: "draft",
  priority: 50,
  effective_from: null,
  effective_to: null,
  owner: "客服运营",
  current_version_id: null,
  versions: [
    {
      id: "ver-1",
      version: "v1.0",
      content: "618 活动期间优惠券退款按实付金额返还。",
      change_summary: "Initial version",
      is_active: false,
      published_at: null,
      created_at: "2026-06-24T10:00:00Z",
      updated_at: "2026-06-24T10:00:00Z",
    },
  ],
  updated_at: "2026-06-24T10:00:00Z",
};

describe("KnowledgeWorkspace", () => {
  beforeEach(() => {
    apiGetMock.mockReset();
    apiPostMock.mockReset();
    apiPutMock.mockReset();
  });

  it("creates a new draft document from the editor flow", async () => {
    const user = userEvent.setup();
    apiGetMock
      .mockResolvedValueOnce({ items: [] })
      .mockResolvedValueOnce({
        items: [
          {
            id: "doc-new",
            title: "618 大促退款补充规则",
            category: "policy",
            status: "draft",
            priority: 50,
            updated_at: "2026-06-24T10:00:00Z",
          },
        ],
      })
      .mockResolvedValueOnce(createdDetail);
    apiPostMock.mockResolvedValueOnce({
      id: "doc-new",
      status: "draft",
      version: "v1.0",
    });

    render(<KnowledgeWorkspace />);

    await user.click(screen.getByRole("button", { name: "新建草稿" }));
    await user.type(screen.getByPlaceholderText("例如：618 大促退款补充规则"), "618 大促退款补充规则");
    await user.type(screen.getByPlaceholderText("客服规则中心 / 运营公告"), "运营公告");
    await user.type(screen.getByPlaceholderText("客服运营"), "客服运营");
    await user.type(screen.getByPlaceholderText("输入会被切块并进入检索的知识正文"), "618 活动期间优惠券退款按实付金额返还。");

    await user.click(screen.getByRole("button", { name: "创建草稿" }));

    await waitFor(() => {
      expect(apiPostMock).toHaveBeenCalledWith("/api/knowledge", {
        title: "618 大促退款补充规则",
        category: "policy",
        tags: [],
        source: "运营公告",
        source_ref: null,
        priority: 50,
        owner: "客服运营",
        content: "618 活动期间优惠券退款按实付金额返还。",
      });
    });

    expect(await screen.findByText("草稿已创建：doc-new。审核完成后即可发布。")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("618 大促退款补充规则")).toBeInTheDocument();
  });
});
