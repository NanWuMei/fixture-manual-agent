"""truth_base 确定性校验：Φ22/Φ22.0/φ22 PASS、Φ23 拦截、IT 等级、mm/m 量级。"""
from app.services.truthbase import check_content

TRUTH = {"hole": "Φ22H12", "grade": "IT7", "depth": "500mm"}


def test_phi_variants_pass():
    r = check_content("底孔为Φ22mm，公差带22H7；另一处 φ22.0 也一致", TRUTH)
    assert not r.has_critical


def test_phi_wrong_value_with_tolerance_intercepted():
    r = check_content("底孔为Φ23H12mm", TRUTH)
    assert r.has_critical
    assert any(i.type == "Data_Conflict" for i in r.issues)


def test_phi_bare_near_miss_is_warning():
    # 裸数值近失配（如钻底孔后扩孔的中间尺寸）→ WARNING 而非 CRITICAL
    r = check_content("先钻Φ21.2底孔，再扩至Φ22", TRUTH)
    assert not r.has_critical
    assert any(i.severity == "WARNING" for i in r.issues)


def test_phi_far_value_ignored():
    # 其它要素的远值（如外圆 Φ40）不拦截
    r = check_content("头部圆筒外径Φ40mm", TRUTH)
    assert r.issues == []


def test_tolerance_grade_changed_intercepted():
    r = check_content("花键底孔Φ22H11", TRUTH)
    assert r.has_critical


def test_it_grade_mismatch():
    r = check_content("尺寸精度达IT8级", TRUTH)
    assert r.has_critical


def test_it_grade_match_pass():
    r = check_content("尺寸精度达IT7级", TRUTH)
    assert not r.has_critical


def test_unit_magnitude_error():
    r = check_content("孔深约500m，需分层切削", TRUTH)
    assert any(i.type == "Unit_Error" for i in r.issues)


def test_empty_truth_no_issue():
    r = check_content("Φ99 任意写", {})
    assert r.issues == []
