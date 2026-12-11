"use client";

import { useState } from "react";
import { useDropzone } from "react-dropzone";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { DocumentMeta } from "@/lib/types";
import FindingCard from "./FindingCard";

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentsTab({ caseId }: { caseId: string }) {
  const qc = useQueryClient();
  const [errors, setErrors] = useState<string[]>([]);

  const { data: docs, isLoading } = useQuery({
    queryKey: ["documents", caseId],
    queryFn: () => api.listDocuments(caseId),
  });

  const { data: findings } = useQuery({
    queryKey: ["findings", caseId],
    queryFn: () => api.listFindings(caseId),
  });

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadDocument(caseId, file),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents", caseId] }),
  });

  const analyze = useMutation({
    mutationFn: (docId: string) => api.analyzeDocument(caseId, docId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["findings", caseId] }),
    onError: (e: Error) => setErrors((p) => [...p, `Analysis: ${e.message}`]),
  });

  const remove = useMutation({
    mutationFn: (docId: string) => api.deleteDocument(caseId, docId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["documents", caseId] });
      qc.invalidateQueries({ queryKey: ["findings", caseId] }); // findings cascade
    },
    onError: (e: Error) => setErrors((p) => [...p, `Delete: ${e.message}`]),
  });

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: (files: File[]) => {
      setErrors([]);
      for (const f of files) {
        upload.mutate(f, {
          onError: (e: Error) =>
            setErrors((prev) => [...prev, `${f.name}: ${e.message}`]),
        });
      }
    },
  });

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div
        {...getRootProps()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition ${
          isDragActive
            ? "border-medical bg-medical/10"
            : "border-line bg-card/40 hover:border-medical/50 hover:bg-card-2"
        }`}
      >
        <input {...getInputProps()} />
        <p className="text-sm font-medium text-heading">
          {isDragActive ? "Drop files here…" : "Drag & drop files, or click to browse"}
        </p>
        <p className="mt-1 text-xs text-body">
          PDF, DOCX, TXT · DICOM (.dcm), JPG, PNG · max 50 MB
        </p>
        {upload.isPending && <p className="mt-2 text-xs text-medical">Uploading…</p>}
      </div>

      {errors.length > 0 && (
        <ul className="mt-3 space-y-1">
          {errors.map((e, i) => (
            <li key={i} className="text-xs text-critical">
              {e}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-6">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
          Uploaded files {docs ? `(${docs.length})` : ""}
        </h3>
        {isLoading && (
          <div className="space-y-2">
            {[0, 1].map((i) => (
              <div key={i} className="skeleton h-12" />
            ))}
          </div>
        )}
        {docs?.length === 0 && (
          <p className="text-sm text-body">No files uploaded yet.</p>
        )}
        <ul className="space-y-2">
          {docs?.map((d) => (
            <DocRow
              key={d.id}
              doc={d}
              onAnalyze={() => analyze.mutate(d.id)}
              analyzing={analyze.isPending && analyze.variables === d.id}
              onDelete={() => {
                if (
                  confirm(
                    `Delete “${d.filename}”? This removes the file from disk and its AI findings.`,
                  )
                ) {
                  remove.mutate(d.id);
                }
              }}
              deleting={remove.isPending && remove.variables === d.id}
            />
          ))}
        </ul>
      </div>

      {findings && findings.length > 0 && (
        <div className="mt-8">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
            AI Findings ({findings.length})
          </h3>
          <div className="space-y-2">
            {findings.map((f) => (
              <FindingCard key={f.id} finding={f} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function DocRow({
  doc,
  onAnalyze,
  analyzing,
  onDelete,
  deleting,
}: {
  doc: DocumentMeta;
  onAnalyze: () => void;
  analyzing: boolean;
  onDelete: () => void;
  deleting: boolean;
}) {
  const isImage = doc.category === "image";
  return (
    <li className="flex items-center gap-3 rounded-lg border border-line bg-card/60 px-3 py-2.5 transition hover:border-medical/30 hover:bg-card">
      <span className="text-lg">{isImage ? "🖼️" : "📄"}</span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-heading">{doc.filename}</p>
        <p className="text-xs text-body">
          {fmtSize(doc.size_bytes)} ·{" "}
          {isImage
            ? "image"
            : doc.has_text
              ? "text extracted"
              : "no text extracted"}
        </p>
      </div>
      <button
        onClick={onAnalyze}
        disabled={analyzing || (!isImage && !doc.has_text)}
        className="shrink-0 rounded-md bg-medical-fill px-2.5 py-1 text-xs font-semibold text-on-accent transition hover:bg-medical-fill-hover disabled:opacity-40"
        title={!isImage && !doc.has_text ? "No text to analyze" : "Run AI analysis"}
      >
        {analyzing ? "Analyzing…" : "Analyze"}
      </button>
      <button
        onClick={onDelete}
        disabled={deleting}
        aria-label="Delete file"
        title="Delete file (removes it from disk)"
        className="shrink-0 rounded-md px-2 py-1 text-xs text-body transition hover:bg-critical/10 hover:text-critical disabled:opacity-40"
      >
        {deleting ? "…" : "Delete"}
      </button>
    </li>
  );
}
