"use client";

import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import type { OutlineChapter } from "@/lib/types";
import * as ops from "@/lib/outline";

interface OutlineTreeProps {
  outline: OutlineChapter[];
  onChange: (next: OutlineChapter[]) => void;
  disabled?: boolean;
}

/**
 * 三级大纲树编辑器：章 / 节 / 目 标题均可改，章可上下换序、增删。
 * 编辑直接调用 onChange，由父组件 PUT 回后端。
 */
export function OutlineTree({ outline, onChange, disabled }: OutlineTreeProps) {
  return (
    <div className="space-y-1">
      {outline.map((ch, ci) => (
        <div key={ci} className="rounded-lg border border-gray-100 bg-white p-2">
          <div className="flex items-center gap-1">
            <span className="w-6 text-xs text-gray-400">{ci + 1}.</span>
            <input
              className="input min-h-0 flex-1 py-1 text-sm font-medium"
              value={ch.title}
              disabled={disabled}
              aria-label={`第${ci + 1}章标题`}
              onChange={(e) => onChange(ops.renameChapter(outline, ci, e.target.value))}
            />
            <IconBtn
              label="上移"
              disabled={disabled || ci === 0}
              onClick={() => onChange(ops.moveChapter(outline, ci, -1))}
            >
              <ArrowUp size={14} />
            </IconBtn>
            <IconBtn
              label="下移"
              disabled={disabled || ci === outline.length - 1}
              onClick={() => onChange(ops.moveChapter(outline, ci, 1))}
            >
              <ArrowDown size={14} />
            </IconBtn>
            <IconBtn
              label="删除本章"
              disabled={disabled}
              onClick={() => onChange(ops.removeChapter(outline, ci))}
            >
              <Trash2 size={14} />
            </IconBtn>
          </div>

          {(ch.sections ?? []).map((sec, si) => (
            <div key={si} className="ml-6 mt-1">
              <div className="flex items-center gap-1">
                <input
                  className="input min-h-0 flex-1 py-0.5 text-[13px]"
                  value={sec.title}
                  disabled={disabled}
                  aria-label={`第${ci + 1}章第${si + 1}节标题`}
                  onChange={(e) => onChange(ops.renameSection(outline, ci, si, e.target.value))}
                />
                <IconBtn
                  label="加目"
                  disabled={disabled}
                  onClick={() => onChange(ops.addSubsection(outline, ci, si))}
                >
                  <Plus size={13} />
                </IconBtn>
                <IconBtn
                  label="删除本节"
                  disabled={disabled}
                  onClick={() => onChange(ops.removeSection(outline, ci, si))}
                >
                  <Trash2 size={13} />
                </IconBtn>
              </div>
              {sec.subsections.map((ss, ki) => (
                <div key={ki} className="ml-6 mt-0.5 flex items-center gap-1">
                  <input
                    className="input min-h-0 flex-1 py-0.5 text-xs text-gray-600"
                    value={ss}
                    disabled={disabled}
                    aria-label={`第${ci + 1}章第${si + 1}节第${ki + 1}目标题`}
                    onChange={(e) =>
                      onChange(ops.renameSubsection(outline, ci, si, ki, e.target.value))
                    }
                  />
                  <IconBtn
                    label="删除该目"
                    disabled={disabled}
                    onClick={() => onChange(ops.removeSubsection(outline, ci, si, ki))}
                  >
                    <Trash2 size={12} />
                  </IconBtn>
                </div>
              ))}
            </div>
          ))}
          <button
            className="ml-6 mt-1 text-xs text-gray-400 hover:text-primary"
            disabled={disabled}
            onClick={() => onChange(ops.addSection(outline, ci))}
          >
            + 加节
          </button>
        </div>
      ))}
      <button
        className="btn-plain min-h-0 w-full py-1 text-sm"
        disabled={disabled}
        onClick={() => onChange(ops.addChapter(outline))}
      >
        + 添加章节
      </button>
    </div>
  );
}

function IconBtn({
  children,
  label,
  onClick,
  disabled,
}: {
  children: React.ReactNode;
  label: string;
  onClick: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="rounded p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600 disabled:opacity-30"
    >
      {children}
    </button>
  );
}
