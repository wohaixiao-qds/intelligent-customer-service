import { Suspense } from "react";

import { WorkspaceNav } from "@/components/workspace-nav";

import { TraceWorkspace } from "./trace-workspace";

export default function TracePage() {
  return (
    <main className="app-shell">
      <WorkspaceNav />
      <div className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <Suspense>
          <TraceWorkspace />
        </Suspense>
      </div>
    </main>
  );
}
