"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiGet, isUnauthorizedError } from "@/lib/api";
import { readRecentSessions, type RecentSession } from "@/lib/recent-sessions";
import type { KnowledgeItem, KnowledgeListResponse } from "@/lib/types";

const workspaceCards = [
  {
    href: "/chat",
    title: "对话工作台",
    summary: "模拟客户提问，查看智能体如何检索、决策和回复。",
    accent: "from-stone-950 to-stone-800",
    cta: "开始对话",
  },
  {
    href: "/trace",
    title: "协作追踪",
    summary: "回放一次问答的路由、检索、风控和工具执行过程。",
    accent: "from-[#9f5a2f] to-[#cf8a58]",
    cta: "查看链路",
  },
  {
    href: "/knowledge",
    title: "知识运营",
    summary: "维护知识草稿、版本和发布状态，确保检索口径一致。",
    accent: "from-[#2f5a66] to-[#6c93a0]",
    cta: "管理知识",
  },
  {
    href: "/tickets",
    title: "人工工单",
    summary: "查看转人工队列，分配坐席并跟进处理进度。",
    accent: "from-[#6a5741] to-[#9a8165]",
    cta: "进入工单",
  },
];

const walkthroughSteps = [
  "先在对话页输入一个优惠券、退货或售后问题。",
  "再到追踪页回放这轮问答的多 Agent 决策过程。",
  "最后在知识库页修改一条规则并重新发布，验证检索立刻更新。",
];

const categoryLabel: Record<string, string> = {
  product: "商品",
  policy: "政策",
  campaign: "活动",
  sop: "流程",
};

type HealthResponse = {
  status: string;
};

export function HomeWorkspace() {
  const [health, setHealth] = useState<string>("checking");
  const [knowledgeItems, setKnowledgeItems] = useState<KnowledgeItem[]>([]);
  const [recentSessions, setRecentSessions] = useState<RecentSession[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setRecentSessions(readRecentSessions());
    }, 0);

    return () => {
      window.clearTimeout(timeoutId);
    };
  }, []);

  useEffect(() => {
    let active = true;

    async function loadOverview() {
      try {
        const [healthResult, knowledgeResult] = await Promise.allSettled([
          apiGet<HealthResponse>("/api/health"),
          apiGet<KnowledgeListResponse>("/api/knowledge"),
        ]);

        if (!active) {
          return;
        }

        if (healthResult.status === "fulfilled") {
          setHealth(healthResult.value.status);
        } else {
          setHealth("offline");
        }

        if (knowledgeResult.status === "fulfilled") {
          setKnowledgeItems(knowledgeResult.value.items);
          setError(null);
          return;
        }

        if (isUnauthorizedError(knowledgeResult.reason)) {
          setKnowledgeItems([]);
          setError("当前未登录，知识库和会话数据需要先登录后才能读取。请先访问 /login。");
          return;
        }

        setKnowledgeItems([]);
        setError("总控台暂时无法读取后端状态，请确认 FastAPI 服务仍在运行。");
      } catch {
        if (!active) {
          return;
        }

        setHealth("offline");
        setError("总控台暂时无法读取后端状态，请确认 FastAPI 服务仍在运行。");
      }
    }

    void loadOverview();

    return () => {
      active = false;
    };
  }, []);

  const publishedCount = knowledgeItems.filter((item) => item.status === "published").length;
  const draftCount = knowledgeItems.length - publishedCount;
  const topKnowledge = knowledgeItems.slice(0, 4);
  const latestSession = recentSessions[0] ?? null;

  return (
    <div className="flex flex-col gap-6">
      <section className="overflow-hidden rounded-[2rem] border border-stone-900/10 bg-stone-950 text-stone-50 shadow-[0_22px_60px_rgba(32,24,20,0.2)]">
        <div className="grid grid-cols-1 gap-0 xl:grid-cols-[1.1fr_0.9fr]">
          <div className="relative overflow-hidden px-5 py-6 sm:px-8 sm:py-8 lg:px-10 lg:py-10">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(159,90,47,0.22),transparent_34%),linear-gradient(135deg,rgba(255,255,255,0.03),transparent_45%)]" />
            <div className="relative space-y-5">
              <span className="inline-flex min-h-11 items-center rounded-full border border-stone-50/15 bg-stone-50/10 px-4 text-xs font-medium tracking-[0.2em] text-stone-200 uppercase">
                Commerce Copilot Console
              </span>

              <div className="space-y-3">
                <h2 className="max-w-3xl text-4xl font-semibold leading-tight sm:text-5xl lg:text-6xl">
                  一眼看清客服系统是否可演示、可追踪、可发布。
                </h2>
                <p className="max-w-2xl text-base leading-7 text-stone-300 sm:text-lg">
                  这里不只是入口，而是总控台。你可以先看健康状态和知识就绪度，再进入对话、追踪、知识和工单四个工作区。
                </p>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <StatusCard
                  label="后端状态"
                  value={health === "healthy" ? "在线" : health === "checking" ? "检查中" : "离线"}
                />
                <StatusCard label="知识文档" value={`${knowledgeItems.length}`} />
                <StatusCard label="已发布" value={`${publishedCount}`} />
              </div>
            </div>
          </div>

          <div className="border-t border-stone-50/10 bg-stone-900/60 px-5 py-6 sm:px-8 sm:py-8 lg:px-10 lg:py-10 xl:border-l xl:border-t-0">
            <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
              演示路径
            </p>
            <div className="mt-4 space-y-3">
              {walkthroughSteps.map((step, index) => (
                <div
                  key={step}
                  className="flex gap-3 rounded-2xl border border-stone-50/10 bg-stone-950/70 p-4"
                >
                  <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-stone-50 text-sm font-semibold text-stone-950">
                    {index + 1}
                  </span>
                  <p className="text-sm leading-6 text-stone-200">{step}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {error ? (
        <section className="rounded-[1.5rem] border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          {error}
        </section>
      ) : null}

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2 2xl:grid-cols-4">
        {workspaceCards.map((card) => (
          <Link
            key={card.href}
            href={card.href}
            className="group overflow-hidden rounded-[1.75rem] border border-stone-900/10 bg-white/75 p-5 shadow-[0_14px_40px_rgba(75,61,48,0.08)] backdrop-blur transition hover:-translate-y-0.5 hover:border-stone-900/20"
          >
            <div className={`h-1.5 rounded-full bg-gradient-to-r ${card.accent}`} />
            <p className="mt-4 font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
              工作区
            </p>
            <h3 className="mt-3 text-2xl font-semibold leading-8 text-stone-950">{card.title}</h3>
            <p className="mt-3 text-base leading-7 text-stone-600">{card.summary}</p>
            <div className="mt-5 inline-flex min-h-11 items-center rounded-full border border-stone-900/10 bg-stone-50 px-4 text-sm font-medium text-stone-800 transition group-hover:border-stone-900/20">
              {card.cta}
            </div>
          </Link>
        ))}
      </section>

      <section className="grid grid-cols-1 gap-4 xl:grid-cols-[0.95fr_1.05fr]">
        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_14px_40px_rgba(75,61,48,0.08)] backdrop-blur sm:p-6">
          <div className="flex flex-col gap-3 border-b border-stone-900/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
                Knowledge Snapshot
              </p>
              <h3 className="mt-1 text-2xl font-semibold text-stone-950">当前知识就绪度</h3>
            </div>
            <Link
              href="/knowledge"
              className="inline-flex min-h-11 items-center justify-center rounded-full border border-stone-900/10 bg-stone-50 px-4 text-sm font-medium text-stone-800 transition hover:border-stone-900/20 hover:bg-white"
            >
              进入知识库
            </Link>
          </div>

          <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <StatusCard label="总文档" value={`${knowledgeItems.length}`} />
            <StatusCard label="已发布" value={`${publishedCount}`} />
            <StatusCard label="草稿" value={`${draftCount}`} />
          </div>

          <div className="mt-5 space-y-3">
            {topKnowledge.length > 0 ? (
              topKnowledge.map((item) => (
                <article
                  key={item.id}
                  className="rounded-[1.4rem] border border-stone-900/10 bg-stone-50 p-4"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-stone-950 px-3 py-1 text-xs font-medium text-stone-50">
                      {categoryLabel[item.category] ?? item.category}
                    </span>
                    <span className="rounded-full border border-stone-900/10 px-3 py-1 text-xs text-stone-600">
                      {item.status}
                    </span>
                  </div>
                  <h4 className="mt-3 text-lg font-semibold text-stone-950">{item.title}</h4>
                  <p className="mt-2 text-sm text-stone-600">
                    Priority {item.priority} · Updated {formatTimestamp(item.updated_at)}
                  </p>
                </article>
              ))
            ) : (
              <div className="rounded-[1.4rem] border border-dashed border-stone-300 bg-stone-50 p-4 text-sm leading-6 text-stone-500">
                还没有读取到知识文档。
              </div>
            )}
          </div>
        </div>

        <div className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_14px_40px_rgba(75,61,48,0.08)] backdrop-blur sm:p-6">
          <div className="flex flex-col gap-3 border-b border-stone-900/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
                Session Relay
              </p>
              <h3 className="mt-1 text-2xl font-semibold text-stone-950">最近一次运行</h3>
            </div>
            {latestSession ? (
              <Link
                href={`/trace?sessionId=${latestSession.sessionId}`}
                className="inline-flex min-h-11 items-center justify-center rounded-full bg-stone-950 px-4 text-sm font-medium text-stone-50 transition hover:bg-stone-800"
              >
                回放这轮协作
              </Link>
            ) : null}
          </div>

          {latestSession ? (
            <div className="mt-5 space-y-4">
              <div className="rounded-[1.5rem] border border-stone-900/10 bg-stone-950 p-5 text-stone-50">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  Latest Question
                </p>
                <p className="mt-3 text-base leading-7 text-stone-100">{latestSession.preview}</p>
                <p className="mt-3 font-mono text-[0.75rem] text-stone-400">
                  {latestSession.sessionId}
                </p>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <QuickAction
                  href={`/chat?sessionId=${latestSession.sessionId}`}
                  title="继续追问"
                  summary="回到对话页，沿用同一会话上下文继续测试。"
                />
                <QuickAction
                  href={`/trace?sessionId=${latestSession.sessionId}`}
                  title="拆解链路"
                  summary="直接打开多智能体追踪页，讲清楚这轮问答的处理过程。"
                />
              </div>
            </div>
          ) : (
            <div className="mt-5 rounded-[1.5rem] border border-dashed border-stone-300 bg-stone-50 p-5 text-sm leading-6 text-stone-500">
              还没有本地最近会话记录。先在对话页完成一轮提问，这里就会自动出现可回放入口。
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function StatusCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-50/10 bg-stone-900/70 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
        {label}
      </p>
      <p className="mt-2 text-lg font-semibold text-stone-50">{value}</p>
    </div>
  );
}

function QuickAction({
  href,
  title,
  summary,
}: {
  href: string;
  title: string;
  summary: string;
}) {
  return (
    <Link
      href={href}
      className="rounded-[1.4rem] border border-stone-900/10 bg-stone-50 p-4 transition hover:border-stone-900/20 hover:bg-stone-100"
    >
      <p className="text-lg font-semibold text-stone-950">{title}</p>
      <p className="mt-2 text-sm leading-6 text-stone-600">{summary}</p>
    </Link>
  );
}

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
