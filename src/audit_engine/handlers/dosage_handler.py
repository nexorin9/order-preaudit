"""剂量限制规则处理器"""

from typing import Dict, Any, List, Optional

from ...rule_parser.models import Rule, Violation, AuditContext


class DosageHandler:
    """剂量限制违规处理器

    检查单次用药剂量或日剂量是否超过允许上限。
    规则 condition 结构::

        {
            "drugs": ["阿莫西林"],       # 目标药品关键词
            "max_single_dose": 1000,     # 单次最大剂量（mg），可选
            "max_daily_dose": 3000,      # 每日最大剂量（mg），可选
            "unit": "mg"                 # 剂量单位，默认 mg
        }

    医嘱字段::

        {
            "drug_name": "阿莫西林",
            "dosage": 500,           # 单次剂量
            "frequency": "tid"       # 给药频次
        }
    """

    # 常用频次 → 每日次数映射
    FREQUENCY_MAP: Dict[str, float] = {
        "qd": 1, "once daily": 1, "每日一次": 1, "1次/日": 1,
        "bid": 2, "twice daily": 2, "每日两次": 2, "2次/日": 2,
        "tid": 3, "three times daily": 3, "每日三次": 3, "3次/日": 3,
        "qid": 4, "four times daily": 4, "每日四次": 4, "4次/日": 4,
        "q8h": 3, "q6h": 4, "q12h": 2,
        "prn": 1, "st": 1, "单次": 1,
    }

    def match(self, rule: Rule, order: Dict[str, Any],
              context: Optional[AuditContext] = None) -> Optional[Violation]:
        condition = rule.condition

        # -- 检查是否是目标药品 --
        target_drugs: List[str] = condition.get("drugs", [])
        drug_name = order.get("drug_name", "")
        if target_drugs and not any(td in drug_name for td in target_drugs):
            return None

        try:
            dosage = float(order.get("dosage", 0) or 0)
        except (TypeError, ValueError):
            return None

        triggered = False
        details: Dict[str, Any] = {}

        # -- 单次剂量检查 --
        max_single = condition.get("max_single_dose")
        if max_single is not None:
            try:
                if dosage > float(max_single):
                    triggered = True
                    details["single_dose"] = dosage
                    details["max_single_dose"] = max_single
            except (TypeError, ValueError):
                pass

        # -- 日剂量检查 --
        max_daily = condition.get("max_daily_dose")
        if max_daily is not None:
            frequency = str(order.get("frequency", "")).strip().lower()
            factor = self.FREQUENCY_MAP.get(frequency, 1.0)
            daily_dose = dosage * factor
            try:
                if daily_dose > float(max_daily):
                    triggered = True
                    details["daily_dose"] = daily_dose
                    details["max_daily_dose"] = max_daily
                    details["frequency"] = frequency
            except (TypeError, ValueError):
                pass

        if not triggered:
            return None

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
            related_items=[drug_name] if drug_name else [],
            metadata={"source": "DosageHandler", **details},
        )
