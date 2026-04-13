"""适应症检查规则处理器"""

from typing import Dict, Any, List, Optional

from ...rule_parser.models import Rule, Violation, AuditContext


class IndicationHandler:
    """适应症检查违规处理器

    检查药品使用是否具备对应的诊断适应症依据。
    规则 condition 结构::

        {
            "drugs": ["阿奇霉素"],            # 目标药品关键词列表
            "required_diagnosis": ["肺炎", "支气管炎"],  # 允许的诊断关键词（任一匹配即合规）
            "patient_type": "inpatient",       # 可选：限制就诊类型
            "department": ["呼吸科"]           # 可选：限制科室
        }

    判断逻辑：
    1. 医嘱药品命中目标药品列表
    2. 诊断中不包含任何允许关键词 → 触发违规
    """

    def match(self, rule: Rule, order: Dict[str, Any],
              context: Optional[AuditContext] = None) -> Optional[Violation]:
        condition = rule.condition

        # -- 检查是否是目标药品 --
        target_drugs: List[str] = condition.get("drugs", [])
        if target_drugs:
            drug_name = order.get("drug_name", "")
            order_drugs: List[str] = self._collect_drug_names(order)
            # 任意一个药品命中 target 才继续检查
            if not any(
                any(td in dn for dn in order_drugs)
                for td in target_drugs
            ):
                return None

        # -- 检查患者类型限制 --
        if "patient_type" in condition and context:
            if context.patient_type != condition["patient_type"]:
                return None

        # -- 检查科室限制 --
        if "department" in condition and context:
            dept_list = condition["department"]
            if isinstance(dept_list, str):
                dept_list = [dept_list]
            if context.department and context.department not in dept_list:
                return None

        # -- 检查适应症诊断 --
        required_diagnosis: List[str] = condition.get("required_diagnosis", [])
        if not required_diagnosis:
            return None  # 无诊断约束则不触发

        diagnosis = order.get("diagnosis", "") or ""
        if context:
            diagnosis = diagnosis or context.additional_info.get("diagnosis", "")

        # 若诊断中存在任意一个关键词，视为合规
        if any(kw in diagnosis for kw in required_diagnosis):
            return None

        # 诊断为空或无适应症依据 → 违规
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
            related_items=self._collect_drug_names(order),
            metadata={
                "source": "IndicationHandler",
                "diagnosis_found": diagnosis,
                "required_diagnosis": required_diagnosis,
            },
        )

    # ------------------------------------------------------------------ #
    #  辅助                                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _collect_drug_names(order: Dict[str, Any]) -> List[str]:
        names: List[str] = []
        for item in order.get("drugs", []):
            if isinstance(item, dict):
                n = item.get("drug_name") or item.get("name", "")
            else:
                n = str(item)
            if n:
                names.append(n)
        single = order.get("drug_name", "")
        if single and single not in names:
            names.append(single)
        return names
