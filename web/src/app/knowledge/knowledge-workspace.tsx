"use client";

import { useEffect, useState, useTransition } from "react";

import { apiDelete, apiGet, apiPost, apiPut, isUnauthorizedError } from "@/lib/api";
import { useMessage } from "@/components/message";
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
  metadataJson: string;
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
  metadataJson: "",
  changeSummary: "",
  content: "",
});

export function KnowledgeWorkspace() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<KnowledgeDetail | null>(null);
  const [mode, setMode] = useState<EditorMode>("edit");
  const [form, setForm] = useState<FormState>(emptyForm);
  const [isLoading, startLoadingTransition] = useTransition();
  const [isSaving, startSavingTransition] = useTransition();
  const message = useMessage();

  const [page, setPage] = useState(1);
  const [pageSize] = useState(8);
  const [total, setTotal] = useState(0);
  const [searchInput, setSearchInput] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [filterCategory, setFilterCategory] = useState<string>("");
  const [filterStatus, setFilterStatus] = useState<string>("");

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const activeVersion = detail?.versions.find((version) => version.is_active) ?? null;
  const latestVersion = detail?.versions.at(-1) ?? null;
  const hasUnpublishedDraft = Boolean(latestVersion && !latestVersion.is_active);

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
      metadataJson: formatMetadataJson(nextDetail.extra_metadata),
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

  function parseMetadataInput(value: string) {
    const trimmed = value.trim();

    if (!trimmed) {
      return { ok: true as const, value: {} as Record<string, unknown> };
    }

    try {
      const parsed = JSON.parse(trimmed);

      if (!isPlainObject(parsed)) {
        return { ok: false as const, message: "metadata 必须是合法 JSON 对象。" };
      }

      return { ok: true as const, value: parsed };
    } catch {
      return { ok: false as const, message: "metadata 必须是合法 JSON 对象。" };
    }
  }

  function updateForm<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function buildListQuery(targetPage: number) {
    const params = new URLSearchParams({
      page: String(targetPage),
      page_size: String(pageSize),
    });
    if (searchTerm.trim()) params.set("q", searchTerm.trim());
    if (filterCategory) params.set("category", filterCategory);
    if (filterStatus) params.set("status", filterStatus);
    return `/api/knowledge?${params.toString()}`;
  }

  function refreshKnowledge(preferredId?: string, targetPage?: number) {
    const requestedPage = targetPage ?? page;
    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeListResponse>(buildListQuery(requestedPage));
        setItems(response.items);
        setTotal(response.total);
        setPage(response.page);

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
        if (isUnauthorizedError(error)) {
          return;
        }
        message.error("知识数据加载失败，请确认后端正在运行。");
      }
    });
  }

  function applySearch() {
    setSearchTerm(searchInput);
    setPage(1);
    refreshKnowledge(undefined, 1);
  }

  function applyFilter(kind: "category" | "status", value: string) {
    if (kind === "category") setFilterCategory(value);
    else setFilterStatus(value);
    setPage(1);
    // refresh with new filter; use a slight trick: compute next params inline
    const params = new URLSearchParams({ page: "1", page_size: String(pageSize) });
    if (searchTerm.trim()) params.set("q", searchTerm.trim());
    if (kind === "category" && value) params.set("category", value);
    else if (filterCategory) params.set("category", filterCategory);
    if (kind === "status" && value) params.set("status", value);
    else if (filterStatus) params.set("status", filterStatus);
    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeListResponse>(`/api/knowledge?${params.toString()}`);
        setItems(response.items);
        setTotal(response.total);
        setPage(response.page);
        const target = response.items[0]?.id ?? null;
        if (target) loadDetail(target);
        else {
          setSelectedId(null);
          setDetail(null);
        }
      } catch (error) {
        if (isUnauthorizedError(error)) return;
        message.error("筛选加载失败，请确认后端正在运行。");
      }
    });
  }

  function gotoPage(target: number) {
    if (target < 1 || target > totalPages || target === page) return;
    refreshKnowledge(undefined, target);
  }

  function deleteCurrent() {
    if (!detail) return;
    const target = detail;
    if (!window.confirm(`确定删除《${target.title}》吗？该操作不可恢复。`)) return;
    startSavingTransition(async () => {
      try {
        await apiDelete(`/api/knowledge/${target.id}`);
        message.success("已删除该文档。");
        const wasFirst = items[0]?.id === target.id;
        refreshKnowledge(undefined, wasFirst && page > 1 ? page - 1 : page);
      } catch (error) {
        if (isUnauthorizedError(error)) return;
        message.error("删除失败，请确认权限或后端状态。");
      }
    });
  }

  function fetchDetail(documentId: string) {
    startLoadingTransition(async () => {
      try {
        const response = await apiGet<KnowledgeDetail>(`/api/knowledge/${documentId}`);
        setDetail(response);
        applyDetailToForm(response);
      } catch (error) {
        setDetail(null);
        if (isUnauthorizedError(error)) {
          return;
        }
        message.error("知识详情加载失败，请确认后端正在运行。");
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
    message.info("创建新的草稿文档，审核后再发布到检索集合。");
    setForm(emptyForm());
  }

  function resetEditor() {
    if (detail) {
      applyDetailToForm(detail);
      message.info("编辑器已重置为当前加载的文档内容。");
      return;
    }

    setForm(emptyForm());
    message.info("编辑器已清空。");
  }

  function saveDraft() {
    const metadataResult = parseMetadataInput(form.metadataJson);

    if (!metadataResult.ok) {
      message.error(metadataResult.message);
      return;
    }

    const payloadBase = {
      title: form.title.trim(),
      category: form.category,
      tags: parseTags(form.tags),
      source: form.source.trim(),
      source_ref: form.sourceRef.trim() || null,
      priority: Number(form.priority || 50),
      owner: form.owner.trim() || null,
      extra_metadata: metadataResult.value,
    };

    if (!payloadBase.title || !payloadBase.source || !form.content.trim()) {
      message.error("保存草稿前必须填写标题、来源和正文内容。");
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

          message.success(`草稿已创建：${response.id}。审核完成后即可发布。`);
          refreshKnowledge(response.id);
          return;
        }

        if (!detail) {
          message.error("请先选择一份文档再进行编辑。");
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

        message.success(
          contentChanged
            ? "草稿已更新，新的知识版本已可发布。"
            : "知识元数据已更新。",
        );
        refreshKnowledge(detail.id);
      } catch (error) {
        if (isUnauthorizedError(error)) {
          return;
        }
        message.error("草稿保存失败，请检查后端日志后重试。");
      }
    });
  }

  function publishLatest() {
    if (!detail) {
      message.error("请先选择一份文档再发布。");
      return;
    }

    startSavingTransition(async () => {
      try {
        await apiPost<KnowledgeMutationResponse, Record<string, never>>(
          `/api/knowledge/${detail.id}/publish`,
          {},
        );
        message.success("最新版本已发布，检索现在会使用更新后的分块内容。");
        refreshKnowledge(detail.id);
      } catch (error) {
        if (isUnauthorizedError(error)) {
          return;
        }
        message.error("发布失败，请确认文档仍然存在且后端服务正常。");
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
        if (isUnauthorizedError(error)) {
          return;
        }
        message.error("知识数据加载失败，请确认后端正在运行。");
      }
    });
  }, [message]);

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
          <SummaryCard label="文档总数" value={`${total}`} />
          <SummaryCard label="本页条数" value={`${items.length}`} />
          <SummaryCard label="总页数" value={`${totalPages}`} />
        </div>

        <div className="mt-5 flex flex-col gap-2 sm:flex-row sm:items-center">
          <input
            type="text"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") applySearch();
            }}
            placeholder="按标题搜索…"
            className="min-h-10 flex-1 rounded-full border border-stone-900/15 bg-white px-4 text-sm text-stone-800 outline-none focus:border-stone-900/40"
          />
          <button
            type="button"
            onClick={applySearch}
            className="min-h-10 rounded-full bg-stone-950 px-4 text-sm font-medium text-stone-50 transition hover:bg-stone-800"
          >
            搜索
          </button>
          <select
            value={filterCategory}
            onChange={(event) => applyFilter("category", event.target.value)}
            className="min-h-10 rounded-full border border-stone-900/15 bg-white px-3 text-sm text-stone-700 outline-none"
          >
            <option value="">全部分类</option>
            <option value="product">商品</option>
            <option value="policy">规则</option>
            <option value="campaign">活动</option>
            <option value="sop">流程</option>
          </select>
          <select
            value={filterStatus}
            onChange={(event) => applyFilter("status", event.target.value)}
            className="min-h-10 rounded-full border border-stone-900/15 bg-white px-3 text-sm text-stone-700 outline-none"
          >
            <option value="">全部状态</option>
            <option value="draft">草稿</option>
            <option value="published">已发布</option>
            <option value="disabled">已停用</option>
          </select>
        </div>

        <div className="mt-4 space-y-3">
          {items.map((item) => {
            const isActive = item.id === selectedId && mode === "edit";

            return (
              <div
                key={item.id}
                className={`flex items-center gap-3 rounded-2xl border p-4 shadow-sm transition ${
                  isActive
                    ? "border-stone-950 bg-stone-950 text-stone-50"
                    : "border-stone-900/10 bg-stone-50 hover:border-stone-900/20 hover:bg-stone-100"
                }`}
              >
                <button
                  type="button"
                  onClick={() => loadDetail(item.id)}
                  className="min-w-0 flex-1 text-left"
                >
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
                  <h3 className="mt-2 truncate text-base font-semibold">{item.title}</h3>
                  <p className={`mt-1 text-xs ${isActive ? "text-stone-300" : "text-stone-600"}`}>
                    优先级 {item.priority} · 更新于 {formatTimestamp(item.updated_at)}
                  </p>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm(`确定删除《${item.title}》吗？该操作不可恢复。`)) {
                      startSavingTransition(async () => {
                        try {
                          await apiDelete(`/api/knowledge/${item.id}`);
                          message.success("已删除该文档。");
                          const wasFirst = items[0]?.id === item.id;
                          refreshKnowledge(undefined, wasFirst && page > 1 ? page - 1 : page);
                        } catch (error) {
                          if (isUnauthorizedError(error)) return;
                          message.error("删除失败，请确认权限或后端状态。");
                        }
                      });
                    }
                  }}
                  className={`shrink-0 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                    isActive
                      ? "border-red-300/40 text-red-200 hover:bg-red-500/20"
                      : "border-red-300/60 text-red-600 hover:bg-red-50"
                  }`}
                >
                  删除
                </button>
              </div>
            );
          })}
          {items.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-stone-300 bg-stone-50 px-4 py-8 text-center text-sm text-stone-500">
              没有匹配的文档。
            </p>
          ) : null}
        </div>

        {/* 分页 */}
        <div className="mt-4 flex items-center justify-between border-t border-stone-900/10 pt-3 text-sm text-stone-600">
          <span>
            第 {page} / {totalPages} 页 · 共 {total} 条
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => gotoPage(1)}
              disabled={page <= 1 || isLoading}
              className="min-h-9 rounded-full border border-stone-900/15 px-3 text-xs font-medium text-stone-700 transition hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
            >
              首页
            </button>
            <button
              type="button"
              onClick={() => gotoPage(page - 1)}
              disabled={page <= 1 || isLoading}
              className="min-h-9 rounded-full border border-stone-900/15 px-3 text-xs font-medium text-stone-700 transition hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
            >
              上一页
            </button>
            <button
              type="button"
              onClick={() => gotoPage(page + 1)}
              disabled={page >= totalPages || isLoading}
              className="min-h-9 rounded-full border border-stone-900/15 px-3 text-xs font-medium text-stone-700 transition hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
            >
              下一页
            </button>
            <button
              type="button"
              onClick={() => gotoPage(totalPages)}
              disabled={page >= totalPages || isLoading}
              className="min-h-9 rounded-full border border-stone-900/15 px-3 text-xs font-medium text-stone-700 transition hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
            >
              末页
            </button>
          </div>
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
                onClick={deleteCurrent}
                disabled={!detail || isSaving}
                className="inline-flex min-h-11 items-center justify-center rounded-full border border-red-400/40 px-4 text-sm font-medium text-red-200 transition hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {isSaving ? "处理中..." : "删除"}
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
                  检索元数据
                </p>
                {Object.keys(detail.extra_metadata ?? {}).length > 0 ? (
                  <>
                    <div className="mt-4 flex flex-wrap gap-2">
                      {Object.entries(detail.extra_metadata).map(([key, value]) => (
                        <span
                          key={key}
                          className="rounded-full border border-stone-50/10 bg-stone-950/80 px-3 py-1 text-xs text-stone-300"
                        >
                          {key}: {formatMetadataValue(value)}
                        </span>
                      ))}
                    </div>
                    <pre className="mt-4 overflow-x-auto rounded-2xl border border-stone-50/10 bg-stone-950/80 p-4 text-xs leading-6 text-stone-300">
                      {formatMetadataJson(detail.extra_metadata)}
                    </pre>
                  </>
                ) : (
                  <p className="mt-3 text-sm leading-6 text-stone-400">暂无检索元数据。</p>
                )}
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
            <Field label="检索元数据 (JSON)">
              <textarea
                value={form.metadataJson}
                onChange={(event) => updateForm("metadataJson", event.target.value)}
                className="min-h-36 w-full rounded-[1.5rem] border border-stone-900/10 bg-white px-4 py-3 font-mono text-sm leading-6 text-stone-900 outline-none transition focus:border-stone-900/30"
                placeholder='输入知识检索元数据 JSON，例如 {"domain":"after_sales","journey_stage":"refund_exchange"}'
                spellCheck={false}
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

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function formatMetadataJson(value: Record<string, unknown>) {
  return JSON.stringify(value, null, 2);
}

function formatMetadataValue(value: unknown) {
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }

  return JSON.stringify(value);
}
