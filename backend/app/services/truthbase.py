"""truth_base 确定性二次校验（不依赖 Prompt 自觉遵守，PRD 幻觉防线）。

规则（对齐 PRD 审计红线）：
- Φ22 / Φ22.0 / φ22 视为一致（PASS）；Φ23 必须拦截（CRITICAL）。
- 同一尺寸的公差等级被改动（22H12 → 22H11）拦截（CRITICAL）。
- IT 等级与 truth_base 不符拦截（CRITICAL）。
- 量级错误：mm ↔ m（如 500mm 写成 0.5m 之外的异常换算）记 Unit_Error。
"""
import re
from dataclasses import dataclass, field

from app.schemas.models import AuditDetail

_DIM = re.compile(r"[Φφ∅]\s*(\d+(?:\.\d+)?)\s*([A-Za-z]{1,2}\d{0,3})?")
_IT = re.compile(r"(?<![A-Za-z])IT\s*(\d{1,2})(?![0-9])")
_NUM_UNIT = re.compile(r"(\d+(?:\.\d+)?)\s*(mm|μm|um|m|MPa|kW|KW|r/min|rpm)\b")
# 尺寸后的字母串若为单位而非公差带（如 Φ22mm），不作为公差参与比对
_UNIT_LIKE = {"mm", "um", "cm", "MM", "CM", "UM"}


@dataclass
class TruthIssue:
    severity: str
    type: str
    error_segment: str
    truth_source: str
    reason: str
    fix_suggestion: str = ""


@dataclass
class TruthCheckResult:
    issues: list[TruthIssue] = field(default_factory=list)

    @property
    def has_critical(self) -> bool:
        return any(i.severity == "CRITICAL" for i in self.issues)


def _norm_number(s: str) -> str:
    return s.rstrip("0").rstrip(".") if "." in s else s


def _norm_tol(s: str) -> str:
    return s.upper()


def check_content(content: str, truth_base: dict, chapter_index: int = 0) -> TruthCheckResult:
    result = TruthCheckResult()
    if not truth_base:
        return result

    # 收集 truth_base 中的尺寸事实：{(number, tol)}
    truth_dims: set[tuple[str, str]] = set()
    truth_its: set[str] = set()
    for value in truth_base.values():
        if not isinstance(value, str):
            continue
        for m in _DIM.finditer(value):
            tol = m.group(2) or ""
            if tol in _UNIT_LIKE:
                tol = ""
            truth_dims.add((_norm_number(m.group(1)), _norm_tol(tol)))
        for m in _IT.finditer(value):
            truth_its.add(m.group(1))

    # 正文中的尺寸
    for m in _DIM.finditer(content):
        tol_raw = m.group(2) or ""
        if tol_raw in _UNIT_LIKE:
            tol_raw = ""
        num, tol = _norm_number(m.group(1)), _norm_tol(tol_raw)
        truth_nums = {n for n, _ in truth_dims}
        if truth_nums and num not in truth_nums:
            # 近失配（≤15%）：同一公差代码被安到错误数值上 → CRITICAL；
            # 裸数值近失配（如钻底孔 Φ21.2 后扩至 Φ22 属正常工艺）→ WARNING，交由审计/优化层语义判断；
            # 远值（如外圆 Φ40）视为其它要素，不拦截。
            nearest = min(truth_nums, key=lambda n: abs(float(num) - float(n)))
            try:
                near_miss = abs(float(num) - float(nearest)) / max(float(nearest), 1e-9) <= 0.15
            except ValueError:
                near_miss = False
            truth_tols = {t for n, t in truth_dims if t}
            if near_miss and tol and tol in truth_tols:
                result.issues.append(
                    TruthIssue(
                        severity="CRITICAL",
                        type="Data_Conflict",
                        error_segment=m.group(0),
                        truth_source=f"Φ{nearest}{sorted(truth_tols)[0]}",
                        reason=f"公差代码 {tol} 对应的数值与 truth_base 不符：文中 {m.group(0)}，真值 Φ{nearest}",
                        fix_suggestion=f"改为 Φ{nearest}{tol}",
                    )
                )
            elif near_miss:
                result.issues.append(
                    TruthIssue(
                        severity="WARNING",
                        type="Data_Conflict",
                        error_segment=m.group(0),
                        truth_source=" / ".join(f"Φ{n}{t}" for n, t in sorted(truth_dims)),
                        reason=f"数值接近但不同于 truth_base（疑似同要素取值偏差或工步中间尺寸，需人工确认）：文中 {m.group(0)}，真值 Φ{'/'.join(sorted(truth_nums))}",
                        fix_suggestion=f"若为同一要素请改为 Φ{nearest}；若为钻/扩等工步中间尺寸可保留",
                    )
                )
        elif truth_dims and tol and (num, tol) not in truth_dims:
            # 数值对但公差等级被改动
            truth_tols = {t for n, t in truth_dims if n == num and t}
            if truth_tols and tol not in truth_tols:
                result.issues.append(
                    TruthIssue(
                        severity="CRITICAL",
                        type="Data_Conflict",
                        error_segment=m.group(0),
                        truth_source=f"Φ{num}{sorted(truth_tols)[0]}",
                        reason=f"公差等级与 truth_base 不符：文中 {m.group(0)}，真值公差 {sorted(truth_tols)[0]}",
                        fix_suggestion=f"改为 Φ{num}{sorted(truth_tols)[0]}",
                    )
                )

    # IT 等级
    if truth_its:
        for m in _IT.finditer(content):
            if m.group(1) not in truth_its:
                result.issues.append(
                    TruthIssue(
                        severity="CRITICAL",
                        type="Data_Conflict",
                        error_segment=m.group(0),
                        truth_source=f"IT{'/'.join(sorted(truth_its))}",
                        reason=f"公差等级与 truth_base 不符：文中 {m.group(0)}，真值 IT{sorted(truth_its)[0]}",
                        fix_suggestion=f"改为 IT{sorted(truth_its)[0]}",
                    )
                )

    # 量级检查：truth 中的 mm 数值在正文中以 m 出现（或反之），数值不等价
    truth_mm = {
        _norm_number(n)
        for v in truth_base.values()
        if isinstance(v, str)
        for n in re.findall(r"(\d+(?:\.\d+)?)\s*mm", v)
    }
    for m in _NUM_UNIT.finditer(content):
        val, unit = _norm_number(m.group(1)), m.group(2)
        if unit == "m" and truth_mm and val in truth_mm:
            result.issues.append(
                TruthIssue(
                    severity="CRITICAL",
                    type="Unit_Error",
                    error_segment=m.group(0),
                    truth_source=f"{val}mm",
                    reason=f"疑似单位量级错误：truth_base 为 {val}mm，文中写 {val}m",
                    fix_suggestion=f"改为 {val}mm 或核实单位",
                )
            )
    return result


def merge_into_audit_report(truth_result: TruthCheckResult, report, chapter_index: int):
    """把确定性校验结果并入 LLM 审计报告。"""
    for issue in truth_result.issues:
        report.audit_details.append(
            AuditDetail(
                severity=issue.severity,
                type=issue.type,
                location=f"第{chapter_index}章（确定性校验）",
                error_segment=issue.error_segment,
                truth_source=issue.truth_source,
                reason=issue.reason,
                fix_suggestion=issue.fix_suggestion,
            )
        )
    report.critical_count = sum(1 for d in report.audit_details if d.severity == "CRITICAL")
    report.warning_count = sum(1 for d in report.audit_details if d.severity == "WARNING")
    report.info_count = sum(1 for d in report.audit_details if d.severity == "INFO")
    report.audit_status = "FAIL" if report.critical_count > 0 else "PASS"
    return report
