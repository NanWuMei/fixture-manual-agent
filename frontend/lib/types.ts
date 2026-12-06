// 与后端 /api/v1 契约对应的类型（第 1 阶段已定，勿随意改动）

export type BackendStatus =
  | "draft"
  | "outline_generating"
  | "outline_ready"
  | "generating"
  | "optimizing"
  | "completed"
  | "failed";

export interface DocConfig {
  title?: string;
  domain?: string;
  doc_type?: string;
  style?: string;
  target_words?: number;
  current_word_count?: number;
  document_ids?: number[];
}

export interface OutlineSection {
  title: string;
  subsections: string[];
}

export interface OutlineChapter {
  chapter_id: number;
  title: string;
  suggested_words: number;
  key_points: string[];
  data_source: string;
  sections?: OutlineSection[];
}

export interface SourceRef {
  chunk_pk: number;
  source: string;
  page: number;
  excerpt: string;
}

export interface SourceMapItem {
  sentence: string;
  refs: SourceRef[];
}

export interface AuditDetail {
  severity: "CRITICAL" | "WARNING" | "INFO";
  type: string;
  location: string;
  error_segment: string;
  truth_source: string;
  reason: string;
  fix_suggestion: string;
}

export interface AuditReport {
  chapter_index?: number;
  audit_status?: string;
  critical_count?: number;
  warning_count?: number;
  info_count?: number;
  audit_details?: AuditDetail[];
}

export interface Chapter {
  id: number;
  index: number;
  title: string;
  content: string;
  summary: string;
  suggested_words: number;
  key_points: string[];
  status: "pending" | "generating" | "auditing" | "optimizing" | "done" | "failed";
  source_map: SourceMapItem[];
  source_refs: SourceRef[];
  audit_report: AuditReport | null;
  error_msg: string | null;
}

export interface ManualSummary {
  id: number;
  title: string;
  status: BackendStatus;
  demand_text: string;
  error_msg: string | null;
  chapter_count: number;
  created_at: string;
}

export interface ManualDetail extends ManualSummary {
  doc_config: DocConfig;
  outline: OutlineChapter[];
  truth_base: Record<string, unknown>;
  terminology: string[];
  chapters: Chapter[];
}

export interface DocumentItem {
  id: number;
  filename: string;
  file_type: string;
  status: "parsing" | "parsed" | "failed";
  error_msg: string | null;
  is_preset: boolean;
  created_at: string | null;
}

export interface SseProgress {
  type: "progress";
  chapter_index: number;
  chapter_title: string;
  stage: "generating" | "auditing" | "optimizing" | "done";
  audit_status?: string;
  critical_count?: number;
}

export interface SseDone {
  type: "done";
  total_ms?: number;
  generation_ms?: number;
  outline?: OutlineChapter[];
  global_terminology?: string[];
  truth_base_init?: Record<string, unknown>;
  // 全局优化统计（后端增量字段）
  terminology_unified?: number;
  format_fixed?: number;
}

export interface SseError {
  type: "error";
  error: { code: string; message: string };
}

export type SseEvent = SseProgress | SseDone | SseError;

export type Role = "student" | "teacher" | "admin";
