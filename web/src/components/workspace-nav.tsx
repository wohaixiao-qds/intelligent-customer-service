"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "概览" },
  { href: "/login", label: "登录" },
  { href: "/chat", label: "对话" },
  { href: "/tickets", label: "工单" },
  { href: "/trace", label: "追踪" },
  { href: "/knowledge", label: "知识库" },
];

export function WorkspaceNav() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-20 border-b border-cyan-400/15 bg-slate-950/70 backdrop-blur-xl">
      <div className="flex w-full flex-col gap-4 px-4 py-3 lg:px-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1">
            <p className="font-mono text-[0.6875rem] uppercase tracking-[0.28em] text-cyan-300/80">
              ◆ Commerce Copilot Console
            </p>
            <h1 className="mt-1 bg-gradient-to-r from-cyan-200 via-sky-200 to-indigo-200 bg-clip-text text-xl font-semibold text-transparent sm:text-2xl">
              智能客服工作台
            </h1>
            <p className="max-w-2xl text-sm leading-6 text-slate-400">
              面向对话、检索、工单和追踪的一体化客服控制台。
            </p>
          </div>
          <nav className="grid grid-cols-3 gap-2 sm:flex sm:flex-wrap sm:items-center">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className={`app-nav-link px-4 text-sm font-medium ${
                  isActive(pathname, link.href) ? "app-nav-link-active" : ""
                }`}
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>
    </header>
  );
}

function isActive(pathname: string | null, href: string) {
  if (!pathname) {
    return false;
  }

  return pathname === href || (href !== "/" && pathname.startsWith(href));
}
