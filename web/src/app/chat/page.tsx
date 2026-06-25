import { Suspense } from "react";

import { WorkspaceNav } from "@/components/workspace-nav";

import { ChatWorkspace } from "./chat-workspace";

export default function ChatPage() {
  return (
    <main className="app-shell flex h-screen max-h-screen flex-col overflow-hidden">
      <WorkspaceNav />
      <div className="mx-auto flex min-h-0 w-full max-w-7xl flex-1 overflow-hidden px-4 py-4 sm:px-6 lg:px-8">
        <Suspense>
          <ChatWorkspace />
        </Suspense>
      </div>
    </main>
  );
}
