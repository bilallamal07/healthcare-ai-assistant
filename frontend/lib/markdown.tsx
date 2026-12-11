"use client";

import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

// Shared, document-style markdown rendering used by both the Chat and Report
// tabs so AI output looks consistent everywhere.
export const markdownComponents: Components = {
  h1: (props) => <h1 className="mb-3 text-xl font-bold text-heading" {...props} />,
  h2: (props) => (
    <h2
      className="mb-2 mt-5 border-b border-line pb-1.5 text-base font-semibold text-medical first:mt-0"
      {...props}
    />
  ),
  h3: (props) => (
    <h3
      className="mb-1 mt-4 text-[15px] font-semibold text-heading first:mt-0"
      {...props}
    />
  ),
  p: (props) => (
    <p className="mb-3 text-[15px] leading-relaxed text-heading last:mb-0" {...props} />
  ),
  ul: (props) => (
    <ul
      className="mb-3 ml-5 list-disc space-y-1.5 text-[15px] text-heading last:mb-0"
      {...props}
    />
  ),
  ol: (props) => (
    <ol
      className="mb-3 ml-5 list-decimal space-y-1.5 text-[15px] text-heading last:mb-0"
      {...props}
    />
  ),
  li: (props) => <li className="leading-relaxed marker:text-muted" {...props} />,
  strong: (props) => <strong className="font-semibold text-medical" {...props} />,
  em: (props) => <em className="italic" {...props} />,
  code: (props) => (
    <code className="rounded bg-card-2 px-1 py-0.5 font-mono text-xs" {...props} />
  ),
  a: (props) => (
    <a
      className="text-medical underline underline-offset-2"
      target="_blank"
      rel="noreferrer"
      {...props}
    />
  ),
  hr: () => <hr className="my-4 border-line" />,
  blockquote: (props) => (
    <blockquote
      className="my-3 border-l-2 border-line pl-3 text-[15px] italic text-body"
      {...props}
    />
  ),
  table: (props) => (
    <div className="my-3 overflow-x-auto">
      <table className="w-full border-collapse text-[15px]" {...props} />
    </div>
  ),
  th: (props) => (
    <th
      className="border border-line px-2 py-1 text-left font-semibold text-heading"
      {...props}
    />
  ),
  td: (props) => <td className="border border-line px-2 py-1 text-body" {...props} />,
};

export function Markdown({ children }: { children: string }) {
  return (
    // Cap the reading measure (~66–70 chars/line) so dense clinical output
    // stays comfortable to read on wide screens. Tables opt out via their own
    // overflow-x-auto wrapper.
    <div className="max-w-[70ch]">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
        {children}
      </ReactMarkdown>
    </div>
  );
}
