"use client";

import { useState } from "react";
import Image from "next/image";
import Sidebar from "@/components/Sidebar";
import Workspace from "@/components/Workspace";
import ContextPanel from "@/components/ContextPanel";
import ThemeToggle from "@/components/ThemeToggle";

export default function Home() {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  return (
    <div className="flex h-screen flex-col">
      {/* Top bar */}
      <header className="glass sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-line px-4">
        <div className="flex items-center gap-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-white p-1">
            <Image
              src="/logo.webp"
              alt="MedAssist logo"
              width={28}
              height={28}
              className="h-full w-full object-contain"
              priority
            />
          </span>
          <span className="text-[15px] font-semibold tracking-tight text-heading">
            MedAssist
          </span>
        </div>
        <div className="flex items-center gap-3">
          <span className="flex items-center gap-2 rounded-full border border-line bg-card/50 px-3 py-1 text-xs text-body">
            <span className="h-1.5 w-1.5 rounded-full bg-success" />
            Local Medical AI Workspace
          </span>
          <ThemeToggle />
        </div>
      </header>

      {/* 3-panel workspace */}
      <div className="flex min-h-0 flex-1">
        <Sidebar selectedId={selectedId} onSelect={setSelectedId} />
        <Workspace caseId={selectedId} />
        <ContextPanel caseId={selectedId} />
      </div>
    </div>
  );
}
