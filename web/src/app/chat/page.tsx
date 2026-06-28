import { Suspense } from "react";

import { WorkspaceNav } from "@/components/workspace-nav";

import { ChatWorkspace } from "./chat-workspace";

export default function ChatPage() {
  return (
    <main className="app-shell flex h-screen max-h-screen flex-col overflow-hidden">
      <WorkspaceNav />
      <div className="flex min-h-0 w-full flex-1 overflow-hidden px-3 py-3 lg:px-4 lg:py-4">
        <Suspense>
          <ChatWorkspace />
        </Suspense>
      </div>
    </main>
  );
}
