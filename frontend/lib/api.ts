import type {
  AnalysisResult,
  Case,
  CaseCreate,
  CaseUpdate,
  ChatMessage,
  DocumentMeta,
  ExercisePlan,
  Finding,
  Report,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail: string = res.statusText;
    try {
      const body = await res.json();
      detail =
        typeof body.detail === "string"
          ? body.detail
          : JSON.stringify(body.detail);
    } catch {
      /* non-JSON error body — keep statusText */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return (await res.json()) as T;
}

const json = { "Content-Type": "application/json" };

export const api = {
  listCases: () => fetch(`${BASE}/cases`).then((r) => handle<Case[]>(r)),

  getCase: (id: string) =>
    fetch(`${BASE}/cases/${id}`).then((r) => handle<Case>(r)),

  createCase: (data: CaseCreate) =>
    fetch(`${BASE}/cases`, {
      method: "POST",
      headers: json,
      body: JSON.stringify(data),
    }).then((r) => handle<Case>(r)),

  updateCase: (id: string, data: CaseUpdate) =>
    fetch(`${BASE}/cases/${id}`, {
      method: "PATCH",
      headers: json,
      body: JSON.stringify(data),
    }).then((r) => handle<Case>(r)),

  deleteCase: async (id: string): Promise<void> => {
    const res = await fetch(`${BASE}/cases/${id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(`${res.status}: delete failed`);
  },

  listDocuments: (caseId: string) =>
    fetch(`${BASE}/cases/${caseId}/documents`).then((r) =>
      handle<DocumentMeta[]>(r),
    ),

  uploadDocument: (caseId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    // No Content-Type header — the browser sets the multipart boundary.
    return fetch(`${BASE}/cases/${caseId}/documents`, {
      method: "POST",
      body: form,
    }).then((r) => handle<DocumentMeta>(r));
  },

  deleteDocument: async (caseId: string, docId: string): Promise<void> => {
    const res = await fetch(`${BASE}/cases/${caseId}/documents/${docId}`, {
      method: "DELETE",
    });
    if (!res.ok) throw new Error(`${res.status}: delete failed`);
  },

  analyzeDocument: (caseId: string, docId: string) =>
    fetch(`${BASE}/cases/${caseId}/documents/${docId}/analyze`, {
      method: "POST",
    }).then((r) => handle<AnalysisResult>(r)),

  listFindings: (caseId: string) =>
    fetch(`${BASE}/cases/${caseId}/findings`).then((r) => handle<Finding[]>(r)),

  listMessages: (caseId: string) =>
    fetch(`${BASE}/cases/${caseId}/messages`).then((r) => handle<ChatMessage[]>(r)),

  // Streaming chat: invokes onToken for each text delta as it arrives.
  streamChat: async (
    caseId: string,
    content: string,
    onToken: (t: string) => void,
  ): Promise<void> => {
    const res = await fetch(`${BASE}/cases/${caseId}/chat`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({ content }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`${res.status}: chat request failed`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      onToken(decoder.decode(value, { stream: true }));
    }
  },

  // Report: returns null when no report exists yet (404).
  getReport: async (caseId: string): Promise<Report | null> => {
    const res = await fetch(`${BASE}/cases/${caseId}/report`);
    if (res.status === 404) return null;
    return handle<Report>(res);
  },

  generateReport: (caseId: string) =>
    fetch(`${BASE}/cases/${caseId}/report/generate`, { method: "POST" }).then((r) =>
      handle<Report>(r),
    ),

  saveReport: (caseId: string, content: string) =>
    fetch(`${BASE}/cases/${caseId}/report`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ content }),
    }).then((r) => handle<Report>(r)),

  // Home exercise plan: returns null when none exists yet (404).
  getExercisePlan: async (caseId: string): Promise<ExercisePlan | null> => {
    const res = await fetch(`${BASE}/cases/${caseId}/exercise-plan`);
    if (res.status === 404) return null;
    return handle<ExercisePlan>(res);
  },

  generateExercisePlan: (caseId: string) =>
    fetch(`${BASE}/cases/${caseId}/exercise-plan/generate`, {
      method: "POST",
    }).then((r) => handle<ExercisePlan>(r)),

  // Exercise thumbnails/GIFs are static files served by the backend.
  mediaUrl: (path: string) => `${BASE}${path}`,
};
