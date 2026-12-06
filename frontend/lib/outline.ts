import type { OutlineChapter, OutlineSection } from "./types";

// 大纲树的纯操作函数（可单测）：改名 / 换序 / 增删（章、节、目）

export function renameChapter(outline: OutlineChapter[], ci: number, title: string): OutlineChapter[] {
  return outline.map((c, i) => (i === ci ? { ...c, title } : c));
}

export function moveChapter(outline: OutlineChapter[], ci: number, delta: -1 | 1): OutlineChapter[] {
  const j = ci + delta;
  if (j < 0 || j >= outline.length) return outline;
  const next = [...outline];
  [next[ci], next[j]] = [next[j], next[ci]];
  return renumber(next);
}

export function removeChapter(outline: OutlineChapter[], ci: number): OutlineChapter[] {
  return renumber(outline.filter((_, i) => i !== ci));
}

export function addChapter(outline: OutlineChapter[]): OutlineChapter[] {
  return [
    ...outline,
    {
      chapter_id: outline.length + 1,
      title: "新章节",
      suggested_words: 500,
      key_points: [],
      data_source: "general_knowledge",
      sections: [],
    },
  ];
}

export function ensureSections(chapter: OutlineChapter): OutlineSection[] {
  return chapter.sections ?? [];
}

export function renameSection(
  outline: OutlineChapter[],
  ci: number,
  si: number,
  title: string,
): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci
      ? {
          ...c,
          sections: ensureSections(c).map((s, j) => (j === si ? { ...s, title } : s)),
        }
      : c,
  );
}

export function renameSubsection(
  outline: OutlineChapter[],
  ci: number,
  si: number,
  ki: number,
  title: string,
): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci
      ? {
          ...c,
          sections: ensureSections(c).map((s, j) =>
            j === si
              ? { ...s, subsections: s.subsections.map((ss, k) => (k === ki ? title : ss)) }
              : s,
          ),
        }
      : c,
  );
}

export function addSection(outline: OutlineChapter[], ci: number): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci
      ? {
          ...c,
          sections: [
            ...ensureSections(c),
            { title: `${ensureSections(c).length + 1} 新节`, subsections: [] },
          ],
        }
      : c,
  );
}

export function removeSection(outline: OutlineChapter[], ci: number, si: number): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci ? { ...c, sections: ensureSections(c).filter((_, j) => j !== si) } : c,
  );
}

export function addSubsection(outline: OutlineChapter[], ci: number, si: number): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci
      ? {
          ...c,
          sections: ensureSections(c).map((s, j) =>
            j === si ? { ...s, subsections: [...s.subsections, "新目"] } : s,
          ),
        }
      : c,
  );
}

export function removeSubsection(
  outline: OutlineChapter[],
  ci: number,
  si: number,
  ki: number,
): OutlineChapter[] {
  return outline.map((c, i) =>
    i === ci
      ? {
          ...c,
          sections: ensureSections(c).map((s, j) =>
            j === si ? { ...s, subsections: s.subsections.filter((_, k) => k !== ki) } : s,
          ),
        }
      : c,
  );
}

function renumber(outline: OutlineChapter[]): OutlineChapter[] {
  return outline.map((c, i) => ({ ...c, chapter_id: i + 1 }));
}
