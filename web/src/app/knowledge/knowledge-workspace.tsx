"use client";

import { useEffect, useState, useTransition } from "react";

import { apiGet, apiPost, apiPut, isUnauthorizedError } from "@/lib/api";
import type {
  KnowledgeDetail,
  KnowledgeItem,
  KnowledgeListResponse,
  KnowledgeMutationResponse,
  KnowledgeVersion,
} from "@/lib/types";

const categoryLabel: Record<string, string> = {
  product: "商品",
  policy: "规则",
  campaign: "活动",
  sop: "流程",
};

const statusLabel: Record<string, string> = {
  draft: "草稿",
  published: "已发布",
  disabled: "已停用",
};

type KnowledgeCategory = keyof typeof categoryLabel;
type EditorMode = "create" | "edit";

type FormState = {
  title: string;
  category: KnowledgeCategory;
  tags: string;
  source: string;
  sourceRef: string;
  owner: string;
  priority: string;
  changeSummary: string;
  content: string;
};

const emptyForm = (): FormState => ({
  title: "",
  category: "policy",
  tags: "",
  source: "",
  sourceRef: "",
  owner: "",
  priority: "50",
  changeSummary: "",
  content: "",
});

export function KnowledgeWorkspace() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<KnowledgeDetail | null>(null);
  const [mode, setMode] = useState<EditorMode>("edit");
  const [form, setForm] = useState<FormState>(emptyForm);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [isLoading, startLoadingTransition] = useTransition();
  const [isSaving, startSavingTransition] = useTransition();

  const activeVersion = detail?.versions.find((version) => version.is_active) ?? null;
  const latestVersion = detail?.versions.at(-1) ?? null;
  const hasUnpublishedDraft = Boolean(latestVersion && !latestVersion.is_active);
  const publishedCount = items.filter((item) => item.status === "published").length;

  function applyDetailToForm(nextDetail: KnowledgeDetail) {
    const seedVersion = nextDetail.versions.find((version) => version.is_active) ?? nextDetail.versions.at(-1);

    setMode("edit");
    setForm({
      title: nextDetail.title,
      category: (nextDetail.category in categoryLabel
        ? nextDetail.category
        : "policy") as KnowledgeCategory,
      tags: nextDetail.tags.join(", "),
      source: nextDetail.source,
      sourceRef: nextDetail.source_ref ?? "",
      owner: nextDetail.owner ?? "",
      priority: `${nextDetail.priority}`,
      changeSummary: "",
      content: seedVersion?.content ?? "",
    });
  }

  function parseTags(value: string) {
    return value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
  }

  function updateForm<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function refreshKnowledge(preferredId?: string) {
    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeListResponse>("/api/knowledge");
        setItems(response.items);

        const targetId =
          preferredId ??
          (selectedId && response.items.some((item) => item.id === selectedId) ? selectedId : null) ??
          response.items[0]?.id ??
          null;

        if (targetId) {
          setSelectedId(targetId);
          const nextDetail = await apiGet<KnowledgeDetail>(`/api/knowledge/${targetId}`);
          setDetail(nextDetail);
          applyDetailToForm(nextDetail);
        } else {
          setSelectedId(null);
          setDetail(null);
        }
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "知识数据加载失败，请确认后端正在运行。",
        );
      }
    });
  }

  function fetchDetail(documentId: string) {
    setError(null);
    setNotice(null);

    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeDetail>(`/api/knowledge/${documentId}`);
        setDetail(response);
        applyDetailToForm(response);
      } catch (error) {
        setDetail(null);
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "知识详情加载失败，请确认后端正在运行。",
        );
      }
    });
  }

  function loadDetail(documentId: string) {
    setSelectedId(documentId);
    fetchDetail(documentId);
  }

  function startCreateDraft() {
    setMode("create");
    setSelectedId(null);
    setNotice("创建新的草稿文档，审核后再发布到检索集合。");
    setError(null);
    setForm(emptyForm());
  }

  function resetEditor() {
    if (detail) {
      applyDetailToForm(detail);
      setNotice("编辑器已重置为当前加载的文档内容。");
      return;
    }

    setForm(emptyForm());
    setNotice("编辑器已清空。");
  }

  function saveDraft() {
    setError(null);
    setNotice(null);

    const payloadBase = {
      title: form.title.trim(),
      category: form.category,
      tags: parseTags(form.tags),
      source: form.source.trim(),
      source_ref: form.sourceRef.trim() || null,
      priority: Number(form.priority || 50),
      owner: form.owner.trim() || null,
    };

    if (!payloadBase.title || !payloadBase.source || !form.content.trim()) {
      setError("保存草稿前必须填写标题、来源和正文内容。");
      return;
    }

    startSavingTransition(async () => {
      try {
        if (mode === "create") {
          const response = await apiPost<KnowledgeMutationResponse, Record<string, unknown>>(
            "/api/knowledge",
            {
              ...payloadBase,
              content: form.content.trim(),
            },
          );

          setNotice(`草稿已创建：${response.id}。审核完成后即可发布。`);
          refreshKnowledge(response.id);
          return;
        }

        if (!detail) {
          setError("请先选择一份文档再进行编辑。");
          return;
        }

        const baseContent = latestVersion?.content ?? "";
        const contentChanged = form.content.trim() !== baseContent.trim();

        await apiPut<KnowledgeMutationResponse, Record<string, unknown>>(
          `/api/knowledge/${detail.id}`,
          {
            ...payloadBase,
            content: contentChanged ? form.content.trim() : undefined,
            change_summary: contentChanged ? form.changeSummary.trim() || "控制台更新" : undefined,
          },
        );

        setNotice(
          contentChanged
            ? "草稿已更新，新的知识版本已可发布。"
            : "知识元数据已更新。",
        );
        refreshKnowledge(detail.id);
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "草稿保存失败，请检查后端日志后重试。",
        );
      }
    });
  }

  function publishLatest() {
    if (!detail) {
      setError("请先选择一份文档再发布。");
      return;
    }

    setError(null);
    setNotice(null);

    startSavingTransition(async () => {
      try {
        await apiPost<KnowledgeMutationResponse, Record<string, never>>(
          `/api/knowledge/${detail.id}/publish`,
          {},
        );
        setNotice("最新版本已发布，检索现在会使用更新后的分块内容。");
        refreshKnowledge(detail.id);
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "发布失败，请确认文档仍然存在且后端服务正常。",
        );
      }
    });
  }

  useEffect(() => {
    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeListResponse>("/api/knowledge");
        setItems(response.items);

        const firstId = response.items[0]?.id ?? null;
        if (firstId) {
          setSelectedId(firstId);
          const nextDetail = await apiGet<KnowledgeDetail>(`/api/knowledge/${firstId}`);
          setDetail(nextDetail);
          applyDetailToForm(nextDetail);
        }
      } catch (error) {
        setError(
          isUnauthorizedError(error)
            ? "当前未登录，请先访问 /login 登录工作台。"
            : "知识数据加载失败，请确认后端正在运行。",
        );
      }
    });
  }, []);

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[0.86fr_1.14fr]">
      <section className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
        <div className="flex flex-col gap-3 border-b border-stone-900/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
              知识库面板
            </p>
            <h2 className="mt-1 text-2xl font-semibold text-stone-950">知识操作台</h2>
          </div>
          <button
            type="button"
            onClick={startCreateDraft}
            className="inline-flex min-h-11 items-center justify-center rounded-full bg-stone-950 px-4 text-sm font-medium text-stone-50 transition hover:bg-stone-800"
          >
            新建草稿
          </button>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <SummaryCard label="文档数" value={`${items.length}`} />
          <SummaryCard label="已发布" value={`${publishedCount}`} />
          <SummaryCard label="草稿数" value={`${items.length - publishedCount}`} />
        </div>

        {error ? (
          <div className="mt-5 rounded-[1.5rem] border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            {error}
          </div>
        ) : null}

        {notice ? (
          <div className="mt-5 rounded-[1.5rem] border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
            {notice}
          </div>
        ) : null}

        <div className="mt-5 space-y-3">
          {items.map((item) => {
            const isActive = item.id === selectedId && mode === "edit";

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => loadDetail(item.id)}
                className={`w-full rounded-[1.5rem] border p-4 text-left shadow-sm transition ${
                  isActive
                    ? "border-stone-950 bg-stone-950 text-stone-50"
                    : "border-stone-900/10 bg-stone-50 hover:border-stone-900/20 hover:bg-stone-100"
                }`}
              >
                <div className="flex flex-col gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-medium ${
                        isActive ? "bg-stone-50 text-stone-950" : "bg-stone-950 text-stone-50"
                      }`}
                    >
                      {categoryLabel[item.category] ?? item.category}
                    </span>
                    <span
                      className={`rounded-full border px-3 py-1 text-xs ${
                        isActive
                          ? "border-stone-50/20 text-stone-200"
                          : "border-stone-900/10 text-stone-600"
                      }`}
                    >
                      {statusLabel[item.status] ?? item.status}
                    </span>
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold">{item.title}</h3>
                    <p className={`mt-2 text-sm ${isActive ? "text-stone-300" : "text-stone-600"}`}>
                      优先级 {item.priority} · 更新于 {formatTimestamp(item.updated_at)}
                    </p>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4">
        <section className="rounded-[1.75rem] border border-stone-900/10 bg-stone-950 p-5 text-stone-50 shadow-[0_12px_40px_rgba(28,25,23,0.2)] sm:p-6">
          <div className="flex flex-col gap-4 border-b border-stone-50/10 pb-4 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                文档详情
              </p>
              <h3 className="mt-2 text-2xl font-semibold text-stone-50">
                {mode === "create" ? "创建新草稿" : detail?.title ?? "请选择一份文档"}
              </h3>
              <p className="mt-3 text-sm leading-6 text-stone-300">
                {mode === "create"
                  ? "编写新的知识条目，后续可分块并发布到检索集合。"
                  : "查看当前支撑检索的权威内容、版本历史与发布状态。"}
              </p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row">
              <button
                type="button"
                onClick={resetEditor}
                className="inline-flex min-h-11 items-center justify-center rounded-full border border-stone-50/10 bg-stone-900/70 px-4 text-sm font-medium text-stone-100 transition hover:border-stone-50/20"
              >
                重置编辑器
              </button>
              <button
                type="button"
                onClick={publishLatest}
                disabled={!detail || isSaving}
                className="inline-flex min-h-11 items-center justify-center rounded-full bg-amber-200 px-4 text-sm font-medium text-stone-950 transition hover:bg-amber-100 disabled:cursor-not-allowed disabled:bg-stone-700 disabled:text-stone-400"
              >
                {isSaving ? "处理中..." : "发布最新版本"}
              </button>
            </div>
          </div>

          {detail ? (
            <div className="mt-5 space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <DetailMetric label="分类" value={categoryLabel[detail.category] ?? detail.category} />
                <DetailMetric label="状态" value={statusLabel[detail.status] ?? detail.status} />
                <DetailMetric label="优先级" value={`${detail.priority}`} />
                <DetailMetric label="负责人" value={detail.owner ?? "未分配"} />
              </div>

              <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                    发布状态
                  </p>
                  {hasUnpublishedDraft ? (
                    <span className="rounded-full bg-amber-200/15 px-3 py-1 text-xs text-amber-200">
                      最新草稿尚未发布
                    </span>
                  ) : (
                    <span className="rounded-full bg-emerald-400/15 px-3 py-1 text-xs text-emerald-300">
                      检索已使用最新版本
                    </span>
                  )}
                </div>
                <p className="mt-3 text-sm leading-6 text-stone-200">
                  当前生效版本：{activeVersion?.version ?? "无"} · 最新版本：
                  {latestVersion?.version ?? "无"}
                </p>
              </div>

              <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  来源与标签
                </p>
                <p className="mt-3 text-sm leading-6 text-stone-200">{detail.source}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {detail.tags.length > 0 ? (
                    detail.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-full border border-stone-50/10 bg-stone-950/80 px-3 py-1 text-xs text-stone-300"
                      >
                        {tag}
                      </span>
                    ))
                  ) : (
                    <span className="text-sm text-stone-400">暂无标签。</span>
                  )}
                </div>
              </div>

              <div className="rounded-3xl border border-stone-50/10 bg-stone-900/70 p-4">
                <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
                  版本历史
                </p>
                <div className="mt-3 space-y-3">
                  {detail.versions.map((version) => (
                    <VersionCard key={version.id} version={version} />
                  ))}
                </div>
              </div>

              <div className="rounded-3xl border border-dashed border-stone-50/15 bg-stone-900/60 p-4 text-sm leading-6 text-stone-300">
                当前版本 ID：{detail.current_version_id ?? "尚未发布"}
                <br />
                最后更新时间：{formatTimestamp(detail.updated_at)}
                <br />
                生效时间：{detail.effective_from ? formatTimestamp(detail.effective_from) : "长期有效"}
                {detail.effective_to ? ` 至 ${formatTimestamp(detail.effective_to)}` : ""}
              </div>
            </div>
          ) : (
            <div className="mt-5 rounded-[1.5rem] border border-dashed border-stone-50/20 bg-stone-900/60 p-6 text-sm leading-6 text-stone-300">
              {isLoading
                ? "正在加载知识详情..."
                : "请从左侧选择一份知识文档，查看它的治理元数据。"}
            </div>
          )}
        </section>

        <section className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
          <div className="flex flex-col gap-2 border-b border-stone-900/10 pb-4">
            <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
              知识编辑器
            </p>
            <h3 className="text-2xl font-semibold text-stone-950">
              {mode === "create" ? "草稿编写" : "元数据与版本编辑"}
            </h3>
            <p className="text-sm leading-6 text-stone-600">
              {mode === "create"
                ? "创建一份带首个草稿版本的新知识文档。"
                : "调整文档元数据，或修改正文以生成新的草稿版本。"}
            </p>
          </div>

          <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
            <Field label="标题">
              <input
                value={form.title}
                onChange={(event) => updateForm("title", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="例如：618 大促退款补充规则"
              />
            </Field>

            <Field label="分类">
              <select
                value={form.category}
                onChange={(event) => updateForm("category", event.target.value as KnowledgeCategory)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
              >
                {Object.entries(categoryLabel).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="来源">
              <input
                value={form.source}
                onChange={(event) => updateForm("source", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="客服规则中心 / 运营公告"
              />
            </Field>

            <Field label="负责人">
              <input
                value={form.owner}
                onChange={(event) => updateForm("owner", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="客服运营"
              />
            </Field>

            <Field label="标签">
              <input
                value={form.tags}
                onChange={(event) => updateForm("tags", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="退款, 活动, 紧急"
              />
            </Field>

            <Field label="优先级">
              <input
                value={form.priority}
                onChange={(event) => updateForm("priority", event.target.value)}
                type="number"
                min="0"
                max="100"
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="50"
              />
            </Field>

            <Field label="来源引用">
              <input
                value={form.sourceRef}
                onChange={(event) => updateForm("sourceRef", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="JIRA-123 / wiki 链接"
              />
            </Field>

            <Field label="变更摘要">
              <input
                value={form.changeSummary}
                onChange={(event) => updateForm("changeSummary", event.target.value)}
                className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="补充 618 活动例外条款"
              />
            </Field>
          </div>

          <div className="mt-4">
            <Field label="正文内容">
              <textarea
                value={form.content}
                onChange={(event) => updateForm("content", event.target.value)}
                className="min-h-48 w-full rounded-[1.5rem] border border-stone-900/10 bg-white px-4 py-3 text-sm leading-6 text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder="输入会被切块并进入检索的知识正文"
              />
            </Field>
          </div>

          <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm leading-6 text-stone-500">
              修改正文会生成新版本，仅修改元数据则会保留当前版本。
            </p>
            <button
              type="button"
              onClick={saveDraft}
              disabled={isSaving}
              className="inline-flex min-h-12 items-center justify-center rounded-full bg-stone-950 px-6 text-sm font-medium text-stone-50 transition hover:bg-stone-800 disabled:cursor-not-allowed disabled:bg-stone-400"
            >
              {isSaving ? "保存中..." : mode === "create" ? "创建草稿" : "保存修改"}
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="space-y-2">
      <span className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
        {label}
      </span>
      {children}
    </label>
  );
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

function DetailMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-50/10 bg-stone-900/70 px-4 py-3">
      <p className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-400">
        {label}
      </p>
      <p className="mt-2 text-base font-semibold text-stone-50">{value}</p>
    </div>
  );
}

function VersionCard({ version }: { version: KnowledgeVersion }) {
  return (
    <article className="rounded-2xl border border-stone-50/10 bg-stone-950/80 px-4 py-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm font-medium text-stone-100">{version.version}</p>
          <p className="mt-1 text-xs text-stone-400">创建于 {formatTimestamp(version.created_at)}</p>
        </div>
        <span
          className={`inline-flex rounded-full px-3 py-1 text-xs ${
            version.is_active ? "bg-emerald-400/15 text-emerald-300" : "bg-stone-50/10 text-stone-300"
          }`}
        >
          {version.is_active ? "当前生效" : "已归档"}
        </span>
      </div>
      <p className="mt-3 text-xs leading-5 text-stone-400">
        发布时间：{version.published_at ? formatTimestamp(version.published_at) : "未发布"}
      </p>
      {version.change_summary ? (
        <p className="mt-2 text-sm leading-6 text-stone-300">{version.change_summary}</p>
      ) : null}
    </article>
  );
}

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString("zh-CN", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}
