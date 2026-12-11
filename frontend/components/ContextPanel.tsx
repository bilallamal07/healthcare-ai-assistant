"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { GENDERS, type Case, type CaseUpdate, type Gender } from "@/lib/types";

type SaveState = "idle" | "saving" | "saved" | "error";

export default function ContextPanel({ caseId }: { caseId: string | null }) {
  const qc = useQueryClient();

  const { data: current } = useQuery({
    queryKey: ["case", caseId],
    queryFn: () => api.getCase(caseId as string),
    enabled: !!caseId,
  });

  // Local form state, resynced whenever the selected case changes.
  const [title, setTitle] = useState("");
  const [age, setAge] = useState("");
  const [gender, setGender] = useState<Gender>("unspecified");
  const [history, setHistory] = useState("");
  const [save, setSave] = useState<SaveState>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Hydrate the form ONCE per case (when its data first arrives). Re-syncing on
  // every server response would clobber an in-progress edit in another field:
  // e.g. saving Title returns the (still-null) age and would wipe a typed value
  // before Age's own blur can save it.
  const hydratedId = useRef<string | null>(null);
  useEffect(() => {
    if (current && hydratedId.current !== current.id) {
      setTitle(current.title);
      setAge(current.age == null ? "" : String(current.age));
      setGender(current.gender);
      setHistory(current.brief_history ?? "");
      hydratedId.current = current.id;
      setSave("idle");
      setErrorMsg(null);
    }
  }, [current]);

  const mutation = useMutation({
    mutationFn: (patch: CaseUpdate) =>
      api.updateCase(caseId as string, patch),
    onMutate: () => {
      setSave("saving");
      setErrorMsg(null);
    },
    onSuccess: (updated: Case) => {
      qc.setQueryData(["case", caseId], updated);
      qc.invalidateQueries({ queryKey: ["cases"] }); // sidebar title
      setSave("saved");
    },
    onError: (e: Error) => {
      setSave("error");
      setErrorMsg(e.message);
    },
  });

  // Only persist a field if it actually changed from the server value.
  function commit(patch: CaseUpdate) {
    if (!caseId || !current) return;
    mutation.mutate(patch);
  }

  if (!caseId) {
    return (
      <aside className="glass flex w-[300px] shrink-0 flex-col border-l border-line">
        <PanelHeader />
        <p className="p-4 text-sm text-body">
          Select a case, or create one, to enter patient details.
        </p>
      </aside>
    );
  }

  return (
    <aside className="glass flex w-[300px] shrink-0 flex-col overflow-y-auto border-l border-line">
      <PanelHeader status={save} error={errorMsg} />

      <form className="space-y-4 p-4" onSubmit={(e) => e.preventDefault()}>
        <Field label="Case Title">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => {
              const v = title.trim();
              if (!v) {
                setTitle(current?.title ?? ""); // revert; title is required
                return;
              }
              if (v !== current?.title) commit({ title: v });
            }}
            className={inputCls}
            placeholder="e.g. Patient X — Neurological Review"
          />
        </Field>

        <Field label="Age">
          <input
            inputMode="numeric"
            value={age}
            onChange={(e) => setAge(e.target.value.replace(/[^0-9]/g, ""))}
            onBlur={() => {
              const next = age === "" ? null : Number(age);
              if (next !== (current?.age ?? null)) commit({ age: next });
            }}
            className={inputCls}
            placeholder="0–120"
          />
        </Field>

        <Field label="Gender">
          <select
            value={gender}
            onChange={(e) => {
              const g = e.target.value as Gender;
              setGender(g);
              if (g !== current?.gender) commit({ gender: g });
            }}
            className={inputCls}
          >
            {GENDERS.map((g) => (
              <option key={g} value={g}>
                {g[0].toUpperCase() + g.slice(1)}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Brief History">
          <textarea
            value={history}
            onChange={(e) => setHistory(e.target.value)}
            onBlur={() => {
              const next = history.trim() === "" ? null : history;
              if (next !== (current?.brief_history ?? null))
                commit({ brief_history: next });
            }}
            rows={5}
            className={`${inputCls} resize-none`}
            placeholder="Presenting complaint, relevant history…"
          />
        </Field>
      </form>
    </aside>
  );
}

const inputCls =
  "w-full rounded-lg border border-line bg-card-2 px-2.5 py-2 text-sm text-heading placeholder:text-faint outline-none transition focus:border-medical/60 focus:ring-2 focus:ring-medical/25";

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold text-heading">
        {label}
      </span>
      {children}
    </label>
  );
}

function PanelHeader({
  status = "idle",
  error,
}: {
  status?: SaveState;
  error?: string | null;
}) {
  return (
    <div className="flex items-center justify-between border-b border-line px-4 py-3">
      <h2 className="text-sm font-semibold text-heading">Patient Info</h2>
      <span className="text-xs">
        {status === "saving" && <span className="text-body">Saving…</span>}
        {status === "saved" && <span className="text-success">Saved ✓</span>}
        {status === "error" && (
          <span className="text-critical" title={error ?? ""}>
            Save failed
          </span>
        )}
      </span>
    </div>
  );
}
