"""违规严重程度评分与拒付金额估算模块

规则：
- severity 基于 规则类型 × 药品/检验类别 综合计算
- estimated_reject_amount 基于规则类型对应的历史拒付区间取均值估算
"""

from typing import Dict, Any, Optional, List

from ..rule_parser.models import Rule, RuleType, Severity


# ------------------------------------------------------------------ #
# 基础严重程度表：规则类型 → 默认严重程度
# ------------------------------------------------------------------ #
_BASE_SEVERITY: Dict[RuleType, Severity] = {
    RuleType.DRUG_INTERACTION:       Severity.CRITICAL,  # 联用风险直接影响安全
    RuleType.TEST_MUTUAL_EXCLUSION:  Severity.WARNING,   # 重复检验，造成浪费
    RuleType.INDICATION_CHECK:       Severity.WARNING,   # 超适应症，医保拒付风险
    RuleType.DOSAGE_LIMIT:           Severity.CRITICAL,  # 超量用药，安全+拒付
    RuleType.UNKNOWN:                Severity.INFO,
}

# 高风险药品关键字 → 升级一级
_HIGH_RISK_DRUG_KEYWORDS: List[str] = [
    "万古霉素", "替加环素", "利奈唑胺", "美罗培南", "亚胺培南",
    "头孢吡肟", "哌拉西林", "左氧氟沙星", "甲硝唑",
    "华法林", "肝素", "低分子肝素", "氯吡格雷",
    "吗啡", "哌替啶", "芬太尼", "羟考酮",
    "地高辛", "胺碘酮", "普罗帕酮",
]

# ------------------------------------------------------------------ #
# 历史拒付金额估算区间（元）：规则类型 → (min, max)
# ------------------------------------------------------------------ #
_REJECT_AMOUNT_RANGE: Dict[RuleType, tuple] = {
    RuleType.DRUG_INTERACTION:       (500.0,  3000.0),
    RuleType.TEST_MUTUAL_EXCLUSION:  (50.0,   300.0),
    RuleType.INDICATION_CHECK:       (200.0,  1500.0),
    RuleType.DOSAGE_LIMIT:           (100.0,  800.0),
    RuleType.UNKNOWN:                (0.0,    100.0),
}

# 严重程度倍率（用于调整估算金额）
_SEVERITY_MULTIPLIER: Dict[Severity, float] = {
    Severity.CRITICAL: 1.5,
    Severity.WARNING:  1.0,
    Severity.INFO:     0.5,
}


class SeverityScorer:
    """严重程度评分器与拒付金额估算器"""

    def compute_severity(
        self,
        rule: Rule,
        order: Dict[str, Any],
        context: Optional[Any] = None,
    ) -> Severity:
        """
        基于规则类型 × 医嘱药品/检验类别，返回最终严重程度。

        升级逻辑：
        1. 取规则自身 severity 与类型默认值中较高者作为基准
        2. 若涉及高风险药品关键字，从 WARNING → CRITICAL
        3. 规则 metadata 中可通过 severity_override 强制覆盖
        """
        # 强制覆盖
        override = rule.metadata.get("severity_override")
        if override:
            try:
                return Severity(override)
            except ValueError:
                pass

        # 基准：取规则自身严重程度与类型默认值较高者
        type_default = _BASE_SEVERITY.get(rule.type, Severity.INFO)
        base = _higher_severity(rule.severity, type_default)

        # 检查是否涉及高风险药品
        drug_names = _extract_drugs_from_order(order)
        if base == Severity.WARNING and _has_high_risk_drug(drug_names):
            base = Severity.CRITICAL

        return base

    def estimate_reject_amount(
        self,
        rule: Rule,
        order: Dict[str, Any],
        severity: Optional[Severity] = None,
        context: Optional[Any] = None,
    ) -> Optional[float]:
        """
        估算预计拒付金额（元）。

        算法：
        - 取规则类型对应历史区间均值
        - 乘以严重程度倍率
        - 若规则 metadata 中有 estimated_reject_amount，直接使用该值
        """
        # 规则预设值优先
        preset = rule.metadata.get("estimated_reject_amount")
        if preset is not None:
            try:
                return float(preset)
            except (TypeError, ValueError):
                pass

        lo, hi = _REJECT_AMOUNT_RANGE.get(rule.type, (0.0, 100.0))
        base_amount = (lo + hi) / 2.0

        sev = severity if severity is not None else rule.severity
        multiplier = _SEVERITY_MULTIPLIER.get(sev, 1.0)

        return round(base_amount * multiplier, 2)


# ------------------------------------------------------------------ #
# 辅助函数
# ------------------------------------------------------------------ #

def _severity_rank(s: Severity) -> int:
    return {Severity.INFO: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}.get(s, 0)


def _higher_severity(a: Severity, b: Severity) -> Severity:
    return a if _severity_rank(a) >= _severity_rank(b) else b


def _extract_drugs_from_order(order: Dict[str, Any]) -> List[str]:
    drugs: List[str] = []
    for item in order.get("drugs", []):
        if isinstance(item, dict):
            name = item.get("drug_name") or item.get("name", "")
        else:
            name = str(item)
        if name:
            drugs.append(name)
    single = order.get("drug_name", "")
    if single and single not in drugs:
        drugs.append(single)
    return drugs


def _has_high_risk_drug(drug_names: List[str]) -> bool:
    for name in drug_names:
        for keyword in _HIGH_RISK_DRUG_KEYWORDS:
            if keyword in name:
                return True
    return False
