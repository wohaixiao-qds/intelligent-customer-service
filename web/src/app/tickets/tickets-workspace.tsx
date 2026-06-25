"use client";

import { useEffect, useState, useTransition } from "react";

import { apiGet, apiPost } from "@/lib/api";
import type {
  AuthMeResponse,
  TicketDetail,
  TicketListResponse,
  TicketSummary,
} from "@/lib/types";

const statusLabel: Record<string, string> = {
  open: "待受理",
  assigned: "已分配",
  pending_customer: "待客户补充",
  resolved: "已解决",
  closed: "已关闭",
};

const priorityLabel: Record<string, string> = {
  low: "低",
  normal: "普通",
  high: "高",
  urgent: "紧急",
};

export function TicketsWorkspace() {
  const [items, setItems] = useState<TicketSummary[]>([]);
  const [detail, setDetail] = useState<TicketDetail | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [me, setMe] = useState<AuthMeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  function refreshTickets(preferredId?: string) {
    startTransition(async () => {
      try {
        const [ticketsResponse, meResponse] = await Promise.all([
          apiGet<TicketListResponse>("/api/tickets"),
          apiGet<AuthMeResponse>("/api/auth/me"),
        ]);
        setItems(ticketsResponse.items);
        setMe(meResponse);

        const nextId =
          preferredId ??
          (selectedId && ticketsResponse.items.some((item) => item.id === selectedId)
            ? selectedId
            : null) ??
          ticketsResponse.items[0]?.id ??
          null;

        if (nextId) {
          const ticket = await apiGet<TicketDetail>(`/api/tickets/${nextId}`);
          setSelectedId(nextId);
          setDetail(ticket);
        } else {
          setSelectedId(null);
          setDetail(null);
        }
      } catch {
        setError("工单数据加载失败，请先登录并确认后端服务正常。");
      }
    });
  }

  useEffect(() => {
    startTransition(async () => {
      try {
        const [ticketsResponse, meResponse] = await Promise.all([
          apiGet<TicketListResponse>("/api/tickets"),
          apiGet<AuthMeResponse>("/api/auth/me"),
        ]);
        setItems(ticketsResponse.items);
        setMe(meResponse);

        const firstId = ticketsResponse.items[0]?.id ?? null;
        if (firstId) {
          const ticket = await apiGet<TicketDetail>(`/api/tickets/${firstId}`);
          setSelectedId(firstId);
          setDetail(ticket);
        }
      } catch {
        setError("工单数据加载失败，请先登录并确认后端服务正常。");
      }
    });
  }, []);

  function loadTicket(ticketId: string) {
    setError(null);
    setNotice(null);

    startTransition(async () => {
      try {
        const ticket = await apiGet<TicketDetail>(`/api/tickets/${ticketId}`);
        setSelectedId(ticketId);
        setDetail(ticket);
      } catch {
        setError("工单详情加载失败。");
      }
    });
  }

  function assignToMe() {
    if (!detail || !me) {
      return;
    }

    setError(null);
    setNotice(null);
    startTransition(async () => {
      try {
        await apiPost<TicketDetail, Record<string, string>>(`/api/tickets/${detail.id}/assign`, {
          assigned_user_id: me.user.id,
          note: "由当前登录坐席接管",
        });
        setNotice("工单已分配给当前登录坐席。");
        refreshTickets(detail.id);
      } catch {
        setError("工单分配失败，请确认当前账号具备管理员或主管权限。");
      }
    });
  }

  function updateStatus(status: "pending_customer" | "resolved" | "closed") {
    if (!detail) {
      return;
    }

    setError(null);
    setNotice(null);
    startTransition(async () => {
      try {
        await apiPost<TicketDetail, Record<string, string>>(`/api/tickets/${detail.id}/status`, {
          status,
          note: `通过工单台更新为 ${status}`,
        });
        setNotice(`工单状态已更新为 ${statusLabel[status] ?? status}。`);
        refreshTickets(detail.id);
      } catch {
        setError("工单状态更新失败。");
      }
    });
  }

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.84fr_1.16fr]">
      <section className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
        <div className="flex flex-col gap-3 border-b border-stone-900/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
              Ticket Queue
            </p>
            <h2 className="mt-1 text-2xl font-semibold text-stone-950">人工接管工单台</h2>
          </div>
          <div className="rounded-2xl bg-stone-100 px-4 py-3 text-sm text-stone-700">
            {items.length} 张工单
          </div>
        </div>

        {error ? (
          <div className="mt-4 rounded-[1.25rem] border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            {error}
          </div>
        ) : null}

        {notice ? (
          <div className="mt-4 rounded-[1.25rem] border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
            {notice}
          </div>
        ) : null}

        <div className="mt-5 space-y-3">
          {items.length > 0 ? (
            items.map((item) => {
              const active = item.id === selectedId;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => loadTicket(item.id)}
                  className={`w-full rounded-[1.4rem] border p-4 text-left transition ${
                    active
                      ? "border-stone-950 bg-stone-950 text-stone-50"
                      : "border-stone-900/10 bg-stone-50 hover:border-stone-900/20 hover:bg-stone-100"
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-medium ${
                        active ? "bg-stone-50 text-stone-950" : "bg-stone-950 text-stone-50"
                      }`}
                    >
                      {priorityLabel[item.priority] ?? item.priority}
                    </span>
                    <span
                      className={`rounded-full border px-3 py-1 text-xs ${
                        active
                          ? "border-stone-50/20 text-stone-200"
                          : "border-stone-900/10 text-stone-600"
                      }`}
                    >
                      {statusLabel[item.status] ?? item.status}
                    </span>
                  </div>
                  <h3 className="mt-3 text-lg font-semibold">{item.subject}</h3>
                  <p className={`mt-2 text-sm leading-6 ${active ? "text-stone-300" : "text-stone-600"}`}>
                    {item.latest_customer_message ?? "暂无客户描述"}
                  </p>
                </button>
              );
            })
          ) : (
            <div className="rounded-[1.4rem] border border-dashed border-stone-300 bg-stone-50 p-4 text-sm leading-6 text-stone-500">
              当前还没有工单。发送一条触发转人工的敏感问题后，这里会自动出现新工单。
            </div>
          )}
        </div>
      </section>

      <section className="rounded-[1.75rem] border border-stone-900/10 bg-stone-950 p-5 text-stone-50 shadow-[0_12px_40px_rgba(28,25,23,0.2)] sm:p-6">
        <div className="border-b border-stone-50/10 pb-4">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
            Ticket Detail
          </p>
          <h3 className="mt-2 text-2xl font-semibold text-stone-50">
            {detail?.subject ?? "选择一张工单"}
          </h3>
        </div>

        {detail ? (
          <div className="mt-5 space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <TicketMetric label="状态" value={statusLabel[detail.status] ?? detail.status} />
              <TicketMetric label="优先级" value={priorityLabel[detail.priority] ?? detail.priority} />
              <TicketMetric label="队列" value={detail.queue_name} />
              <TicketMetric label="来源" value={detail.source} />
            </div>

            <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                客户上下文
              </p>
              <p className="mt-3 text-sm leading-6 text-stone-200">
                {detail.latest_customer_message ?? detail.summary ?? "暂无描述"}
              </p>
              <p className="mt-3 text-xs text-stone-400">
                handoff_reason: {detail.handoff_reason ?? "manual"}
              </p>
            </div>

            <div className="flex flex-col gap-3 sm:flex-row">
              <button
                type="button"
                onClick={assignToMe}
                disabled={isPending}
                className="inline-flex min-h-11 items-center justify-center rounded-full bg-amber-200 px-4 text-sm font-medium text-stone-950 transition hover:bg-amber-100 disabled:cursor-not-allowed disabled:bg-stone-700 disabled:text-stone-400"
              >
                分配给我
              </button>
              <button
                type="button"
                onClick={() => updateStatus("pending_customer")}
                disabled={isPending}
                className="inline-flex min-h-11 items-center justify-center rounded-full border border-stone-50/10 bg-stone-900/70 px-4 text-sm font-medium text-stone-100"
              >
                标记待客户补充
              </button>
              <button
                type="button"
                onClick={() => updateStatus("resolved")}
                disabled={isPending}
                className="inline-flex min-h-11 items-center justify-center rounded-full border border-stone-50/10 bg-stone-900/70 px-4 text-sm font-medium text-stone-100"
              >
                标记已解决
              </button>
            </div>

            <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                活动记录
              </p>
              <div className="mt-3 space-y-3">
                {detail.activities.map((activity) => (
                  <article
                    key={activity.id}
                    className="rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3"
                  >
                    <p className="text-sm font-medium text-stone-100">{activity.activity_type}</p>
                    <p className="mt-2 text-sm leading-6 text-stone-300">
                      {activity.note ?? "无备注"}
                    </p>
                    <p className="mt-2 text-xs text-stone-400">
                      {new Date(activity.created_at).toLocaleString("en-US", {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </p>
                  </article>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-5 rounded-[1.5rem] border border-dashed border-stone-50/20 bg-stone-900/60 p-6 text-sm leading-6 text-stone-300">
            选择左侧的一张工单，即可查看转人工原因、接管状态和处理活动。
          </div>
        )}
      </section>
    </div>
  );
}

function TicketMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-50/10 bg-stone-900/70 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
        {label}
      </p>
      <p className="mt-2 text-base font-semibold text-stone-50">{value}</p>
    </div>
  );
}
