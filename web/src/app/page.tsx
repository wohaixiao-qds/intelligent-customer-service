import { WorkspaceNav } from "@/components/workspace-nav";
import { HomeWorkspace } from "./home-workspace";

export default function Home() {
  return (
    <main className="app-shell">
      <WorkspaceNav />
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6 lg:px-8">
        <HomeWorkspace />
      </div>
    </main>
  );
}
