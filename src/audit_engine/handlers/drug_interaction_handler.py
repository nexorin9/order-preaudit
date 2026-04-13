"""抗生素联用规则处理器"""

from typing import Dict, Any, List, Optional

from ...rule_parser.models import Rule, Violation, AuditContext


class DrugInteractionHandler:
    """药物联用违规处理器

    处理单条医嘱内的多药联用违规检测。
    规则 condition 结构::

        {
            "drugs": ["头孢曲松", "甲硝唑"],   # 必须同时出现的药品（AND 逻辑）
            "logic": "AND"                     # AND | OR，默认 AND
        }
    """

    def match(self, rule: Rule, order: Dict[str, Any],
              context: Optional[AuditContext] = None) -> Optional[Violation]:
        """检查单条医嘱是否存在药物联用违规"""
        condition = rule.condition
        required_drugs: List[str] = condition.get("drugs", [])
        logic: str = condition.get("logic", "AND").upper()

        if not required_drugs:
            return None

        order_drugs = self._extract_drugs(order)
        if not order_drugs:
            return None

        if logic == "AND":
            triggered = all(
                any(req in drug for drug in order_drugs)
                for req in required_drugs
            )
        elif logic == "OR":
            triggered = any(
                any(req in drug for drug in order_drugs)
                for req in required_drugs
            )
        else:
            triggered = False

        if not triggered:
            return None

        return self._build_violation(rule, order, context,
                                     related_items=order_drugs)

    # ------------------------------------------------------------------ #
    #  辅助                                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_drugs(order: Dict[str, Any]) -> List[str]:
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

    @staticmethod
    def _build_violation(rule: Rule, order: Dict[str, Any],
                         context: Optional[AuditContext],
                         related_items: List[str]) -> Violation:
        patient_id = order.get("patient_id", "")
        if not patient_id and context:
            patient_id = context.patient_id
        return Violation(
            rule_id=rule.rule_id,
            rule_name=rule.name,
            rule_type=rule.type,
            order_id=order.get("order_id", ""),
            patient_id=patient_id,
            severity=rule.severity,
            message=rule.violation_msg,
            suggestion=rule.suggestion,
            related_items=related_items,
            metadata={"source": "DrugInteractionHandler"},
        )
