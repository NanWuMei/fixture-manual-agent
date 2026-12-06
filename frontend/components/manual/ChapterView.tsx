"use client";

import React, { useCallback, useRef, useState } from "react";
import { Check, Pencil, X } from "lucide-react";
import type { Chapter } from "@/lib/types";

interface TipState {
  x: number;
  y: number;
  sentence: string;
  refs: Chapter["source_map"][number]["refs"];
}

interface ContentSection {
  title: string;
  paragraphs: string[];
}

interface ChapterViewProps {
  chapter: Chapter;
  editable?: boolean;
  onSave?: (content: string) => Promise<boolean>;
}

/** 正文渲染：引用知识库的句子高亮，悬停/点击弹出 原文片段 + 文档名 + 页码。 */
export function ChapterView({ chapter, editable = false, onSave }: ChapterViewProps) {
  const [tip, setTip] = useState<TipState | null>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sections, setSections] = useState(() => splitContent(chapter.content ?? ""));
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showTip = useCallback(
    (e: React.MouseEvent | React.FocusEvent, sentence: string) => {
      if (hideTimer.current) clearTimeout(hideTimer.current);
      const item = chapter.source_map?.find((i) => i.sentence === sentence);
      if (!item) return;
      const rect = (e.target as HTMLElement).getBoundingClientRect();
      setTip({
        x: Math.min(rect.left, window.innerWidth - 440),
        y: rect.bottom + 6,
        sentence,
        refs: item.refs,
      });
    },
    [chapter.source_map],
  );

  const scheduleHide = useCallback(() => {
    if (hideTimer.current) clearTimeout(hideTimer.current);
    hideTimer.current = setTimeout(() => setTip(null), 250);
  }, []);

  const save = async () => {
    if (!onSave || saving) return;
    setSaving(true);
    const saved = await onSave(joinContent(sections));
    setSaving(false);
    if (saved) setEditing(false);
  };

  // 网页端隐藏 〔来源Mn〕 标记（它们用于导出 docx 的批注锚定）
  const displayContent = (chapter.content ?? "").replace(/〔来源M\d+〕/g, "");
  const sentences = new Set((chapter.source_map ?? []).map((i) => i.sentence));
  const parts = splitBySentences(displayContent, sentences);

  return (
    <div className="relative">
      {editable && (
        <div className="mb-2 flex justify-end gap-2">
          {editing ? (
            <>
              <button
                className="btn-plain"
                disabled={saving}
                onClick={() => {
                  setSections(splitContent(chapter.content ?? ""));
                  setEditing(false);
                }}
              >
                <X size={14} aria-hidden />
                取消
              </button>
              <button className="btn-primary" disabled={saving} onClick={save}>
                <Check size={14} aria-hidden />
                {saving ? "保存中…" : "保存修改"}
              </button>
            </>
          ) : (
            <button className="btn-plain" onClick={() => setEditing(true)}>
              <Pencil size={14} aria-hidden />
              编辑正文
            </button>
          )}
        </div>
      )}

      {editing ? (
        <div className="space-y-3 rounded-xl border border-blue-100 bg-white p-4">
          <p className="text-xs text-gray-500">可直接修改各小节正文，完成后点击“保存修改”。</p>
          {sections.map((section, index) => (
            <label key={index} className="block">
              {section.title && (
                <span className="mb-1 block text-sm font-medium text-gray-700">{section.title}</span>
              )}
              <textarea
                aria-label={section.title || "本章正文"}
                className="input min-h-40 w-full resize-y whitespace-pre-wrap leading-7"
                value={section.paragraphs.join("\n")}
                onChange={(e) =>
                  setSections((current) =>
                    current.map((item, i) =>
                      i === index ? { ...item, paragraphs: e.target.value.split("\n") } : item,
                    ),
                  )
                }
              />
            </label>
          ))}
        </div>
      ) : (
        <article
          className="whitespace-pre-wrap rounded-xl border border-gray-100 bg-white p-6 text-sm leading-8"
          onMouseLeave={scheduleHide}
        >
          {parts.map((p, i) =>
            p.highlight ? (
              <mark
                key={i}
                tabIndex={0}
                className="cursor-help rounded-sm bg-amber-100 px-0.5 underline decoration-dotted decoration-amber-500 underline-offset-2"
                onMouseEnter={(e) => showTip(e, p.text)}
                onMouseLeave={scheduleHide}
                onFocus={(e) => showTip(e, p.text)}
                onBlur={scheduleHide}
              >
                {p.text}
              </mark>
            ) : (
              <span key={i}>{p.text}</span>
            ),
          )}
          {!displayContent && <span className="text-gray-400">（本章尚无内容）</span>}
        </article>
      )}

      {tip && !editing && (
        <div
          role="tooltip"
          className="fixed z-40 max-w-md rounded-lg border border-amber-400 bg-white p-3 text-xs shadow-lg"
          style={{ left: tip.x, top: tip.y }}
          onMouseEnter={() => hideTimer.current && clearTimeout(hideTimer.current)}
          onMouseLeave={scheduleHide}
        >
          {tip.refs.map((r, i) => (
            <div key={i} className="mb-2 last:mb-0">
              <div className="font-medium text-primary">
                来源: [{r.source}
                {r.page ? `, 第${r.page}页` : ""}]
              </div>
              <div className="mt-0.5 text-gray-600">原文：{r.excerpt}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function splitContent(content: string): ContentSection[] {
  const lines = content.split("\n");
  const sections: ContentSection[] = [];
  let current: ContentSection = { title: "", paragraphs: [] };
  for (const line of lines) {
    if (/^\d+(?:\.\d+)?\s+\S+/.test(line.trim())) {
      if (current.title || current.paragraphs.length) sections.push(current);
      current = { title: line, paragraphs: [] };
    } else {
      current.paragraphs.push(line);
    }
  }
  sections.push(current);
  return sections;
}

function joinContent(sections: ContentSection[]): string {
  return sections
    .map((section) => [section.title, ...section.paragraphs].filter((line) => line !== "").join("\n"))
    .filter(Boolean)
    .join("\n");
}

function splitBySentences(
  content: string,
  highlighted: Set<string>,
): { text: string; highlight: boolean }[] {
  if (!highlighted.size || !content) return [{ text: content, highlight: false }];
  const sorted = [...highlighted].sort((a, b) => b.length - a.length);
  const pattern = new RegExp(sorted.map((s) => escapeRegExp(s)).join("|"), "g");
  const parts: { text: string; highlight: boolean }[] = [];
  let last = 0;
  for (const m of content.matchAll(pattern)) {
    const idx = m.index ?? 0;
    if (idx > last) parts.push({ text: content.slice(last, idx), highlight: false });
    parts.push({ text: m[0], highlight: true });
    last = idx + m[0].length;
  }
  if (last < content.length) parts.push({ text: content.slice(last), highlight: false });
  return parts;
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
