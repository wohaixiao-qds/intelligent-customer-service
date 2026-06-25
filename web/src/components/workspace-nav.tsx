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
    <header className="sticky top-0 z-20 border-b border-stone-900/10 bg-white/70 backdrop-blur-xl">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1">
            <p className="font-mono text-xs uppercase tracking-[0.24em] text-stone-500">
              Commerce Copilot Console
            </p>
            <h1 className="mt-1 text-xl font-semibold text-stone-950 sm:text-2xl">
              智能客服工作台
            </h1>
            <p className="max-w-2xl text-sm leading-6 text-stone-600">
              面向对话、检索、工单和追踪的一体化客服控制台。
            </p>
          </div>
          <nav className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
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
