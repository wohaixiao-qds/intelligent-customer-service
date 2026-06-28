"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";

import { apiPost } from "@/lib/api";
import { writeAuthSession } from "@/lib/auth";
import type { AuthTokenResponse } from "@/lib/types";

export function LoginWorkspace() {
  const router = useRouter();
  const [tenantSlug, setTenantSlug] = useState("demo-enterprise");
  const [email, setEmail] = useState("admin@demo.local");
  const [password, setPassword] = useState("Admin@123456");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  function submitLogin() {
    setError(null);
    setNotice(null);

    startTransition(async () => {
      try {
        const response = await apiPost<AuthTokenResponse, Record<string, string>>("/api/auth/login", {
          tenant_slug: tenantSlug,
          email,
          password,
        });

        writeAuthSession({
          accessToken: response.access_token,
          tenantSlug: response.tenant.slug,
          tenantName: response.tenant.name,
          userEmail: response.user.email,
          userName: response.user.full_name,
          role: response.user.role,
          expiresAt: response.expires_at,
        });
        setNotice("登录成功，正在进入工作台…");
        router.replace("/chat");
      } catch {
        setError("登录失败，请检查租户、邮箱和密码，或确认后端已完成企业初始化。");
      }
    });
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[0.88fr_1.12fr]">
      <section className="rounded-[1.75rem] border border-stone-900/10 bg-stone-950 p-5 text-stone-50 shadow-[0_12px_40px_rgba(28,25,23,0.2)] sm:p-6">
        <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
          Enterprise Access
        </p>
        <h2 className="mt-2 text-3xl font-semibold">企业登录入口</h2>
        <p className="mt-3 text-sm leading-6 text-stone-300">
          现在工作台已经启用租户隔离和角色鉴权。先登录，再访问对话、追踪和知识库接口。
        </p>

        <div className="mt-5 space-y-3 rounded-[1.5rem] border border-stone-50/10 bg-stone-900/70 p-4">
          <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-400">
            Demo Credentials
          </p>
          <p className="text-sm leading-6 text-stone-200">Tenant: `demo-enterprise`</p>
          <p className="text-sm leading-6 text-stone-200">Email: `admin@demo.local`</p>
          <p className="text-sm leading-6 text-stone-200">Password: `Admin@123456`</p>
        </div>
      </section>

      <section className="rounded-[1.75rem] border border-stone-900/10 bg-white/80 p-5 shadow-[0_12px_40px_rgba(87,83,78,0.08)] backdrop-blur sm:p-6">
        <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
          Sign In
        </p>
        <div className="mt-4 space-y-4">
          <Field label="Tenant Slug">
            <input
              value={tenantSlug}
              onChange={(event) => setTenantSlug(event.target.value)}
              className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
            />
          </Field>
          <Field label="Email">
            <input
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
            />
          </Field>
          <Field label="Password">
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="min-h-12 w-full rounded-2xl border border-stone-900/10 bg-white px-4 text-sm text-stone-900 outline-none transition focus:border-stone-900/30"
            />
          </Field>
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

        <button
          type="button"
          onClick={submitLogin}
          disabled={isPending}
          className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-full bg-stone-950 px-6 text-sm font-medium text-stone-50 transition hover:bg-stone-800 disabled:cursor-not-allowed disabled:bg-stone-400"
        >
          {isPending ? "登录中..." : "登录工作台"}
        </button>
      </section>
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
    <label className="block space-y-2">
      <span className="font-mono text-[0.6875rem] uppercase tracking-[0.22em] text-stone-500">
        {label}
      </span>
      {children}
    </label>
  );
}
