"use client";

import { Modal } from "@/components/ui/Modal";

interface OptimizeModalProps {
  open: boolean;
  terminologyUnified: number;
  formatFixed: number;
  elapsedSeconds: number;
  onClose: () => void;
}

/** 全局优化完成弹窗：统一术语 X 处、修正格式 Y 处。 */
export function OptimizeModal({
  open,
  terminologyUnified,
  formatFixed,
  elapsedSeconds,
  onClose,
}: OptimizeModalProps) {
  return (
    <Modal open={open} title="全局优化完成" onClose={onClose}>
      <p className="py-2 text-sm text-gray-700">
        优化完成！共统一术语 <b className="text-primary">{terminologyUnified}</b> 处，修正格式{" "}
        <b className="text-primary">{formatFixed}</b> 处，耗时 {elapsedSeconds.toFixed(0)}s。
      </p>
      <div className="mt-2 flex justify-end">
        <button className="btn-primary" onClick={onClose}>
          知道了
        </button>
      </div>
    </Modal>
  );
}
