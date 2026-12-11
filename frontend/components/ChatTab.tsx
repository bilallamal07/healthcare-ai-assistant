"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Markdown } from "@/lib/markdown";
import type { ChatMessage } from "@/lib/types";

export default function ChatTab({ caseId }: { caseId: string }) {
  const qc = useQueryClient();
  const { data: history, isLoading: historyLoading } = useQuery({
    queryKey: ["messages", caseId],
    queryFn: () => api.listMessages(caseId),
  });

  const [input, setInput] = useState("");
  const [pending, setPending] = useState<{ user: string; assistant: string } | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [history, pending]);

  async function send() {
    const content = input.trim();
    if (!content || pending) return;
    setInput("");
    setError(null);
    setPending({ user: content, assistant: "" });
    try {
      await api.streamChat(caseId, content, (tok) =>
        setPending((p) => (p ? { ...p, assistant: p.assistant + tok } : p)),
      );
      await qc.invalidateQueries({ queryKey: ["messages", caseId] });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(null);
    }
  }

  const empty = !historyLoading && (!history || history.length === 0) && !pending;

  return (
    <div className="flex flex-1 flex-col">
      <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-6">
        {historyLoading && (
          <div className="space-y-3">
            <div className="flex justify-end">
              <div className="skeleton h-9 w-1/2" />
            </div>
            <div className="flex justify-start">
              <div className="skeleton h-24 w-3/4" />
            </div>
          </div>
        )}
        {empty && (
          <p className="mt-8 text-center text-sm text-body">
            Ask about this patient — e.g. “Summarize the findings and compare them
            with the labs.” Responses use the case history, documents, and findings.
          </p>
        )}
        {history?.map((m) => (
          <Bubble key={m.id} role={m.role} content={m.content} />
        ))}
        {pending && (
          <>
            <Bubble role="user" content={pending.user} />
            <Bubble
              role="assistant"
              content={pending.assistant || "…"}
            />
          </>
        )}
        {error && <p className="text-sm text-critical">{error}</p>}
      </div>

      <div className="glass border-t border-line p-3">
        <div className="flex items-end gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            rows={1}
            placeholder="Ask a question…  (Enter to send, Shift+Enter for newline)"
            className="max-h-32 flex-1 resize-none rounded-xl border border-line bg-card-2 px-3.5 py-2.5 text-sm text-heading placeholder:text-faint outline-none transition focus:border-medical/60 focus:ring-2 focus:ring-medical/25"
          />
          <button
            onClick={send}
            disabled={!input.trim() || !!pending}
            className="shrink-0 rounded-xl bg-medical-fill px-4 py-2.5 text-sm font-semibold text-on-accent transition hover:bg-medical-fill-hover active:scale-[0.99] disabled:opacity-40"
          >
            {pending ? "…" : "Send"}
          </button>
        </div>
      </div>
    </div>
  );
}

function Bubble({
  role,
  content,
}: {
  role: ChatMessage["role"];
  content: string;
}) {
  const isUser = role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] animate-rise rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed shadow-sm ${
          isUser
            ? "whitespace-pre-wrap bg-medical-fill text-on-accent"
            : "border border-line bg-card/70 text-heading"
        }`}
      >
        {isUser ? content : <Markdown>{content}</Markdown>}
      </div>
    </div>
  );
}
