"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { API_NOTICE_ERROR, API_NOTICE_UNAUTHORIZED } from "@/lib/api";
import { clearAuthSession } from "@/lib/auth";
import { useMessage } from "@/components/message";

// 全局 API 拦截消费层：
// - 监听 api.ts 发出的 unauthorized / error 事件
// - 通过统一的 useMessage() 弹出提示
// - 收到 401 时清掉本地 session 并延迟跳转登录页
export function ApiGuard() {
  const router = useRouter();
  const message = useMessage();

  useEffect(() => {
    const handleUnauthorized = (event: Event) => {
      const detail = (event as CustomEvent<{ message: string }>).detail;
      message.warn(detail?.message ?? "登录已失效，请重新登录。", { duration: 0 });
      clearAuthSession();
      window.setTimeout(() => {
        router.replace("/login");
      }, 1200);
    };

    const handleError = (event: Event) => {
      const detail = (event as CustomEvent<{ message: string }>).detail;
      message.error(detail?.message ?? "请求异常，请稍后重试。");
    };

    window.addEventListener(API_NOTICE_UNAUTHORIZED, handleUnauthorized as EventListener);
    window.addEventListener(API_NOTICE_ERROR, handleError as EventListener);

    return () => {
      window.removeEventListener(API_NOTICE_UNAUTHORIZED, handleUnauthorized as EventListener);
      window.removeEventListener(API_NOTICE_ERROR, handleError as EventListener);
    };
  }, [router, message]);

  return null;
}
