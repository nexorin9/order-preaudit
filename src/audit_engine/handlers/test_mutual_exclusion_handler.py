"""检验项目互斥规则处理器"""

from typing import Dict, Any, List, Optional

from ...rule_parser.models import Rule, Violation, AuditContext


class TestMutualExclusionHandler:
    """检验项目互斥违规处理器

    处理单条医嘱内同时开具互斥检验项目的检测。
    规则 condition 结构::

        {
            "tests": ["血糖", "糖化血红蛋白"],  # 互斥项目列表（至少 2 项）
            "logic": "MUTEX"                    # 目前仅支持 MUTEX
        }
    """

    def match(self, rule: Rule, order: Dict[str, Any],
              context: Optional[AuditContext] = None) -> Optional[Violation]:
        """检查单条医嘱是否同时包含互斥检验项目"""
        condition = rule.condition
        mutex_tests: List[str] = condition.get("tests", [])

        if len(mutex_tests) < 2:
            return None

        order_tests = self._extract_tests(order)
        if not order_tests:
            return None

        matched = [
            req for req in mutex_tests
            if any(req in t for t in order_tests)
        ]
        if len(matched) < 2:
            return None

        return self._build_violation(rule, order, context,
                                     related_items=matched)

    # ------------------------------------------------------------------ #
    #  辅助                                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_tests(order: Dict[str, Any]) -> List[str]:
        tests: List[str] = []
        for item in order.get("lab_items", []) + order.get("exam_items", []):
            if isinstance(item, dict):
                name = item.get("test_name") or item.get("name", "")
            else:
                name = str(item)
            if name:
                tests.append(name)
        single = order.get("test_name", "")
        if single and single not in tests:
            tests.append(single)
        return tests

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
            metadata={"source": "TestMutualExclusionHandler"},
        )
