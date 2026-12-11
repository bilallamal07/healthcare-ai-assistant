"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Case } from "@/lib/types";

export default function Sidebar({
  selectedId,
  onSelect,
}: {
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const qc = useQueryClient();
  const [menuOpenId, setMenuOpenId] = useState<string | null>(null);

  const { data: cases, isLoading, isError } = useQuery({
    queryKey: ["cases"],
    queryFn: api.listCases,
  });

  const createCase = useMutation({
    mutationFn: () => api.createCase({ title: "Untitled Case" }),
    onSuccess: (created: Case) => {
      qc.invalidateQueries({ queryKey: ["cases"] });
      onSelect(created.id);
    },
  });

  const deleteCase = useMutation({
    mutationFn: (id: string) => api.deleteCase(id),
    onSuccess: (_data, id) => {
      qc.invalidateQueries({ queryKey: ["cases"] });
      if (id === selectedId) onSelect(null); // deselect if the open case was deleted
      setMenuOpenId(null);
    },
  });

  return (
    <aside className="glass flex w-60 shrink-0 flex-col border-r border-line">
      <div className="p-3">
        <button
          onClick={() => createCase.mutate()}
          disabled={createCase.isPending}
          className="w-full rounded-lg bg-medical-fill px-3 py-2.5 text-sm font-semibold text-on-accent transition hover:bg-medical-fill-hover active:scale-[0.99] disabled:opacity-50"
        >
          {createCase.isPending ? "Creating…" : "+ New Case"}
        </button>
      </div>

      <div className="px-3 pb-1 text-xs font-semibold uppercase tracking-wide text-muted">
        Cases
      </div>

      <nav className="flex-1 overflow-y-auto px-2 pb-3">
        {isLoading && (
          <div className="space-y-1.5 px-1 py-1">
            {[80, 64, 72].map((w, i) => (
              <div key={i} className="skeleton h-8" style={{ width: `${w}%` }} />
            ))}
          </div>
        )}
        {isError && (
          <p className="px-2 py-2 text-sm text-critical">
            Cannot reach API. Is the backend running on :8000?
          </p>
        )}
        {cases?.length === 0 && (
          <p className="px-2 py-2 text-sm text-body">No cases yet.</p>
        )}
        <ul className="space-y-1">
          {cases?.map((c) => (
            <li key={c.id} className="group relative flex items-center">
              <button
                onClick={() => onSelect(c.id)}
                className={`min-w-0 flex-1 truncate rounded-lg px-2.5 py-2 text-left text-sm transition ${
                  c.id === selectedId
                    ? "bg-medical/10 font-medium text-medical shadow-[inset_2px_0_0_var(--color-medical)]"
                    : "text-heading hover:bg-card-2"
                }`}
              >
                {c.title}
              </button>

              <button
                aria-label="Case options"
                onClick={() =>
                  setMenuOpenId((cur) => (cur === c.id ? null : c.id))
                }
                className="ml-1 rounded px-1.5 py-1 text-body opacity-0 transition hover:bg-card-2 group-hover:opacity-100 aria-expanded:opacity-100"
                aria-expanded={menuOpenId === c.id}
              >
                ⋯
              </button>

              {menuOpenId === c.id && (
                <>
                  {/* click-away backdrop */}
                  <div
                    className="fixed inset-0 z-10"
                    onClick={() => setMenuOpenId(null)}
                  />
                  <div className="absolute right-1 top-9 z-20 w-32 overflow-hidden rounded-md border border-line bg-card shadow-lg">
                    <button
                      onClick={() => {
                        if (
                          confirm(
                            `Delete “${c.title}”? This also removes its documents, findings, chat, and report.`,
                          )
                        ) {
                          deleteCase.mutate(c.id);
                        } else {
                          setMenuOpenId(null);
                        }
                      }}
                      disabled={deleteCase.isPending}
                      className="block w-full px-3 py-2 text-left text-sm text-critical transition hover:bg-critical/10 disabled:opacity-50"
                    >
                      Delete case
                    </button>
                  </div>
                </>
              )}
            </li>
          ))}
        </ul>
      </nav>

      <footer className="border-t border-line px-3 pt-3 pb-6 text-right text-xs text-muted">
        Designed by Jamal_dz
      </footer>
    </aside>
  );
}
