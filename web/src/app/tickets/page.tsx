import { WorkspaceNav } from "@/components/workspace-nav";

import { TicketsWorkspace } from "./tickets-workspace";

export default function TicketsPage() {
  return (
    <main className="app-shell">
      <WorkspaceNav />
      <div className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <TicketsWorkspace />
      </div>
    </main>
  );
}
