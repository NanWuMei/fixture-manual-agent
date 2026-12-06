"use client";

import { useState } from "react";
import { Modal } from "@/components/ui/Modal";
import { api } from "@/lib/api";

interface FeedbackModalProps {
  open: boolean;
  docId: number;
  onClose: () => void;
}

/** 导出前采纳/拒绝反馈弹窗（埋点 1202：FeedbackScore 1 / -1 + 原因）。 */
export function FeedbackModal({ open, docId, onClose }: FeedbackModalProps) {
  const [score, setScore] = useState<1 | -1 | null>(null);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  const submit = async () => {
    if (score === null || submitting) return;
    setSubmitting(true);
    try {
      await api("/events", {
        method: "POST",
        body: { event_id: 1202, doc_id: docId, payload: { FeedbackScore: score, Reason: reason } },
      });
      setDone(true);
      setTimeout(onClose, 800);
    } catch {
      // 埋点失败不阻塞导出
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal open={open} title="对本次生成结果的反馈" onClose={onClose}>
      {done ? (
        <p className="py-4 text-center text-sm text-green-600">感谢反馈！</p>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-gray-600">生成内容是否满足要求？（反馈仅用于改进生成质量）</p>
          <div className="flex gap-3">
            <button
              className={`btn flex-1 ${score === 1 ? "bg-green-600 text-white" : "btn-plain"}`}
              onClick={() => setScore(1)}
            >
              采纳，直接可用
            </button>
            <button
              className={`btn flex-1 ${score === -1 ? "bg-red-500 text-white" : "btn-plain"}`}
              onClick={() => setScore(-1)}
            >
              需要修改
            </button>
          </div>
          <div>
            <label className="label" htmlFor="feedback-reason">
              原因（选填）
            </label>
            <textarea
              id="feedback-reason"
              className="input min-h-[80px]"
              placeholder="如：切削用量数据有误 / 定位方案描述不够专业…"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button className="btn-plain" onClick={onClose}>
              跳过
            </button>
            <button className="btn-primary" disabled={score === null || submitting} onClick={submit}>
              提交并继续导出
            </button>
          </div>
        </div>
      )}
    </Modal>
  );
}
