"""审核引擎核心类"""

import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from ..rule_parser.models import RuleSet, Rule, Violation, Severity, RuleType, AuditContext
from ..rule_parser import load_rules
from .severity_scorer import SeverityScorer

logger = logging.getLogger(__name__)


class AuditEngine:
    """医嘱审核引擎

    负责加载规则集并对医嘱数据进行实时预审核。
    支持三种审核模式：
    - audit_order：审核单条医嘱（适用于含多药/多检验的单张处方）
    - audit_batch：批量审核医嘱列表，同时检测跨医嘱联用违规
    - audit_patient_orders：以患者为维度，审核同一患者的全部医嘱
    """

    def __init__(self):
        self.rule_sets: List[RuleSet] = []
        self._handlers: Dict[RuleType, Any] = {}
        self._scorer = SeverityScorer()

    # ------------------------------------------------------------------ #
    #  规则加载                                                            #
    # ------------------------------------------------------------------ #

    def load_rules(self, filepath: str) -> int:
        """加载规则文件（JSON / YAML / Excel），返回加载的规则数量"""
        rule_set = load_rules(filepath)
        self.rule_sets.append(rule_set)
        rule_count = len(rule_set.get_enabled_rules())
        logger.info(f"加载规则文件 {filepath}，共 {rule_count} 条规则")
        return rule_count

    def load_rules_from_dir(self, dirpath: str) -> int:
        """从目录加载所有规则文件，返回加载的规则总数"""
        total = 0
        path = Path(dirpath)
        if not path.exists():
            logger.warning(f"规则目录不存在: {dirpath}")
            return 0

        for rule_file in sorted(path.glob("*.json")):
            total += self.load_rules(str(rule_file))
        for rule_file in sorted(path.glob("*.yaml")):
            total += self.load_rules(str(rule_file))
        for rule_file in sorted(path.glob("*.yml")):
            total += self.load_rules(str(rule_file))

        logger.info(f"从目录 {dirpath} 加载规则，总计 {total} 条")
        return total

    def register_handler(self, rule_type: RuleType, handler: Any) -> None:
        """注册规则类型处理器（供 Task 10 使用）"""
        self._handlers[rule_type] = handler
        logger.debug(f"注册处理器: {rule_type.value}")

    # ------------------------------------------------------------------ #
    #  审核接口                                                            #
    # ------------------------------------------------------------------ #

    def audit_order(self, order: Dict[str, Any],
                    context: Optional[AuditContext] = None) -> List[Violation]:
        """审核单条医嘱（含多药/多检验的完整处方）

        对于 drug_interaction 和 test_mutual_exclusion 规则，
        检查 order 内 drugs 列表或 tests 列表中是否同时含有违规组合。
        """
        violations = []

        for rule_set in self.rule_sets:
            for rule in rule_set.get_enabled_rules():
                handler = self._handlers.get(rule.type)
                if handler:
                    try:
                        violation = handler.match(rule, order, context)
                        if violation:
                            violations.append(violation)
                    except Exception as e:
                        logger.error(f"规则 {rule.rule_id} 处理器执行出错: {e}")
                else:
                    violation = self._match_rule(rule, order, context)
                    if violation:
                        violations.append(violation)

        return violations

    def audit_batch(self, orders: List[Dict[str, Any]],
                    context: Optional[AuditContext] = None) -> List[Violation]:
        """批量审核医嘱列表

        除逐条审核外，还会按患者分组，对同一患者的全部医嘱执行跨医嘱联用检测
        （drug_interaction / test_mutual_exclusion）。
        """
        all_violations: List[Violation] = []

        # 1. 逐条审核（indication_check / dosage_limit 等）
        for i, order in enumerate(orders):
            try:
                order_violations = self.audit_order(order, context)
                all_violations.extend(order_violations)
            except Exception as e:
                logger.error(f"审核医嘱 {order.get('order_id', i)} 时出错: {e}")

        # 2. 按患者分组，执行跨医嘱联用检测
        cross_violations = self._cross_order_audit(orders, context)
        # 去重：避免与逐条审核结果重复（同 rule_id + patient_id 相同则跳过）
        existing_keys = {(v.rule_id, v.patient_id) for v in all_violations}
        for v in cross_violations:
            if (v.rule_id, v.patient_id) not in existing_keys:
                all_violations.append(v)
                existing_keys.add((v.rule_id, v.patient_id))

        return all_violations

    def audit_patient_orders(self, patient_id: str,
                              orders: List[Dict[str, Any]],
                              context: Optional[AuditContext] = None) -> List[Violation]:
        """以患者为维度审核其全部医嘱（跨医嘱检测）"""
        if context is None:
            context = AuditContext(
                patient_id=patient_id,
                patient_type="outpatient",
                department="",
                doctor_id="",
                visit_date="",
            )
        return self.audit_batch(orders, context)

    # ------------------------------------------------------------------ #
    #  内部：默认规则匹配逻辑                                              #
    # ------------------------------------------------------------------ #

    def _match_rule(self, rule: Rule, order: Dict[str, Any],
                    context: Optional[AuditContext]) -> Optional[Violation]:
        """根据规则类型分发到对应的匹配函数"""
        if rule.type == RuleType.DRUG_INTERACTION:
            matched = self._match_drug_interaction_single(rule, order)
        elif rule.type == RuleType.TEST_MUTUAL_EXCLUSION:
            matched = self._match_test_exclusion_single(rule, order)
        elif rule.type == RuleType.INDICATION_CHECK:
            matched = self._match_indication(rule, order, context)
        elif rule.type == RuleType.DOSAGE_LIMIT:
            matched = self._match_dosage(rule, order)
        else:
            matched = self._match_default(rule, order, context)

        if matched:
            return self._build_violation(rule, order, context)
        return None

    # ---- drug_interaction：单医嘱内多药联用 ---- #

    def _match_drug_interaction_single(self, rule: Rule,
                                        order: Dict[str, Any]) -> bool:
        """检查单条医嘱内是否存在药物联用违规

        order 结构支持两种形式：
        1. order["drugs"] = [{"drug_name": "..."}, ...]  (多药处方)
        2. order["drug_name"] = "..."                    (单药医嘱，不触发联用规则)
        """
        condition = rule.condition
        required_drugs: List[str] = condition.get("drugs", [])
        logic: str = condition.get("logic", "AND").upper()

        if not required_drugs:
            return False

        # 获取医嘱中的所有药品名
        order_drugs = self._extract_order_drugs(order)
        if not order_drugs:
            return False

        if logic == "AND":
            # 全部违规药品均在医嘱中 → 触发违规
            return all(
                any(req in drug for drug in order_drugs)
                for req in required_drugs
            )
        elif logic == "OR":
            return any(
                any(req in drug for drug in order_drugs)
                for req in required_drugs
            )
        return False

    # ---- test_mutual_exclusion：单医嘱内检验项目互斥 ---- #

    def _match_test_exclusion_single(self, rule: Rule,
                                      order: Dict[str, Any]) -> bool:
        """检查单条医嘱内是否同时包含互斥的检验项目"""
        condition = rule.condition
        mutex_tests: List[str] = condition.get("tests", [])
        logic: str = condition.get("logic", "MUTEX").upper()

        if len(mutex_tests) < 2:
            return False

        order_tests = self._extract_order_tests(order)
        if not order_tests:
            return False

        if logic == "MUTEX":
            matched_count = sum(
                1 for req in mutex_tests
                if any(req in t for t in order_tests)
            )
            return matched_count >= 2
        return False

    # ---- indication_check ---- #

    def _match_indication(self, rule: Rule, order: Dict[str, Any],
                           context: Optional[AuditContext]) -> bool:
        """检查药品使用是否符合适应症要求"""
        condition = rule.condition

        # 检查 drug_name 是否在规则约束的药品列表中
        drug_name = order.get("drug_name", "")
        target_drugs: List[str] = condition.get("drugs", [])
        if target_drugs and not any(d in drug_name for d in target_drugs):
            return False

        # 检查患者类型限制
        if "patient_type" in condition:
            if context and context.patient_type != condition["patient_type"]:
                return False

        # 检查科室限制
        if "department" in condition:
            dept_list = condition["department"]
            if isinstance(dept_list, str):
                dept_list = [dept_list]
            if context and context.department not in dept_list:
                return False

        # 检查适应症关键字（需要诊断字段匹配）
        required_diagnosis: List[str] = condition.get("required_diagnosis", [])
        if required_diagnosis:
            diagnosis = order.get("diagnosis", "") or (
                context.additional_info.get("diagnosis", "") if context else ""
            )
            if not any(d in diagnosis for d in required_diagnosis):
                return True  # 无适应症依据 → 违规

        return False

    # ---- dosage_limit ---- #

    def _match_dosage(self, rule: Rule, order: Dict[str, Any]) -> bool:
        """检查用药剂量是否超标"""
        condition = rule.condition

        # 检查药品名称
        drug_name = order.get("drug_name", "")
        target_drugs: List[str] = condition.get("drugs", [])
        if target_drugs and not any(d in drug_name for d in target_drugs):
            return False

        max_daily_dose = condition.get("max_daily_dose")
        if max_daily_dose is None:
            return False

        try:
            dosage = float(order.get("dosage", 0) or 0)
            frequency_factor = self._frequency_to_factor(
                str(order.get("frequency", ""))
            )
            daily_dose = dosage * frequency_factor
            return daily_dose > float(max_daily_dose)
        except (TypeError, ValueError):
            return False

    # ---- 通用默认匹配 ---- #

    def _match_default(self, rule: Rule, order: Dict[str, Any],
                        context: Optional[AuditContext]) -> bool:
        """通用默认规则匹配（处理 UNKNOWN 类型等）

        只有当至少有一个显式条件匹配时才返回 True，
        避免 age_restriction 等未知类型规则在无匹配条件时误触发。
        """
        condition = rule.condition

        # 如果没有任何已知条件字段，默认不触发
        if "order_type" not in condition and "drug_name" not in condition \
                and "department" not in condition and "patient_type" not in condition:
            return False

        if "order_type" in condition:
            if order.get("order_type") != condition["order_type"]:
                return False

        if "drug_name" in condition:
            if condition["drug_name"] not in order.get("drug_name", ""):
                return False

        if "department" in condition:
            if context and context.department != condition["department"]:
                return False

        if "patient_type" in condition:
            if context and context.patient_type != condition["patient_type"]:
                return False

        return True

    # ---- 跨医嘱联用检测 ---- #

    def _cross_order_audit(self, orders: List[Dict[str, Any]],
                            context: Optional[AuditContext]) -> List[Violation]:
        """按患者分组，对每组所有医嘱执行跨医嘱联用检测"""
        violations: List[Violation] = []

        # 按 patient_id 分组
        patient_orders: Dict[str, List[Dict[str, Any]]] = {}
        for order in orders:
            pid = order.get("patient_id", "__unknown__")
            patient_orders.setdefault(pid, []).append(order)

        for pid, p_orders in patient_orders.items():
            if len(p_orders) < 2:
                continue
            ctx = context
            if ctx is None:
                ctx = AuditContext(
                    patient_id=pid, patient_type="outpatient",
                    department="", doctor_id="", visit_date=""
                )
            for rule_set in self.rule_sets:
                for rule in rule_set.get_enabled_rules():
                    if rule.type == RuleType.DRUG_INTERACTION:
                        v = self._match_drug_interaction_cross(rule, p_orders, ctx)
                        if v:
                            violations.append(v)
                    elif rule.type == RuleType.TEST_MUTUAL_EXCLUSION:
                        v = self._match_test_exclusion_cross(rule, p_orders, ctx)
                        if v:
                            violations.append(v)

        return violations

    def _match_drug_interaction_cross(self, rule: Rule,
                                       orders: List[Dict[str, Any]],
                                       context: AuditContext) -> Optional[Violation]:
        """跨医嘱药物联用检测：将多条医嘱的药品合并后匹配"""
        condition = rule.condition
        required_drugs: List[str] = condition.get("drugs", [])
        if not required_drugs:
            return None

        all_drugs: List[str] = []
        for order in orders:
            all_drugs.extend(self._extract_order_drugs(order))

        if not all_drugs:
            return None

        matched = all(
            any(req in drug for drug in all_drugs)
            for req in required_drugs
        )
        if not matched:
            return None

        # 找到违规的代表性医嘱
        rep_order = next(
            (o for o in orders
             if any(any(req in d for req in required_drugs)
                    for d in self._extract_order_drugs(o))),
            orders[0]
        )
        return self._build_violation(rule, rep_order, context,
                                     related_items=required_drugs,
                                     meta={"scope": "cross_order", "total_orders": len(orders)})

    def _match_test_exclusion_cross(self, rule: Rule,
                                     orders: List[Dict[str, Any]],
                                     context: AuditContext) -> Optional[Violation]:
        """跨医嘱检验互斥检测：将多条医嘱的检验项合并后匹配"""
        condition = rule.condition
        mutex_tests: List[str] = condition.get("tests", [])
        if len(mutex_tests) < 2:
            return None

        all_tests: List[str] = []
        for order in orders:
            all_tests.extend(self._extract_order_tests(order))

        if not all_tests:
            return None

        matched_count = sum(
            1 for req in mutex_tests
            if any(req in t for t in all_tests)
        )
        if matched_count < 2:
            return None

        rep_order = next(
            (o for o in orders if self._extract_order_tests(o)),
            orders[0]
        )
        return self._build_violation(rule, rep_order, context,
                                     related_items=mutex_tests,
                                     meta={"scope": "cross_order", "total_orders": len(orders)})

    # ------------------------------------------------------------------ #
    #  辅助方法                                                            #
    # ------------------------------------------------------------------ #

    def _extract_order_drugs(self, order: Dict[str, Any]) -> List[str]:
        """从医嘱字典中提取所有药品名称列表"""
        drugs = []
        # 形式1: drugs 字段（列表）
        for item in order.get("drugs", []):
            if isinstance(item, dict):
                name = item.get("drug_name") or item.get("name", "")
            else:
                name = str(item)
            if name:
                drugs.append(name)
        # 形式2: drug_name 字段（字符串）
        single = order.get("drug_name", "")
        if single and single not in drugs:
            drugs.append(single)
        return drugs

    def _extract_order_tests(self, order: Dict[str, Any]) -> List[str]:
        """从医嘱字典中提取所有检验项目名称"""
        tests = []
        # 形式1: lab_items / exam_items 列表
        for item in order.get("lab_items", []) + order.get("exam_items", []):
            if isinstance(item, dict):
                name = item.get("test_name") or item.get("name", "")
            else:
                name = str(item)
            if name:
                tests.append(name)
        # 形式2: test_name 字段
        single = order.get("test_name", "")
        if single and single not in tests:
            tests.append(single)
        return tests

    @staticmethod
    def _frequency_to_factor(frequency: str) -> float:
        """将给药频次转换为每日次数（用于日剂量计算）"""
        freq_map = {
            "qd": 1, "once daily": 1, "每日一次": 1, "1次/日": 1,
            "bid": 2, "twice daily": 2, "每日两次": 2, "2次/日": 2,
            "tid": 3, "three times daily": 3, "每日三次": 3, "3次/日": 3,
            "qid": 4, "four times daily": 4, "每日四次": 4, "4次/日": 4,
            "q8h": 3, "q6h": 4, "q12h": 2,
            "prn": 1, "st": 1, "单次": 1,
        }
        normalized = frequency.strip().lower()
        return freq_map.get(normalized, 1.0)

    def _build_violation(self, rule: Rule, order: Dict[str, Any],
                          context: Optional[AuditContext],
                          related_items: Optional[List[str]] = None,
                          meta: Optional[Dict[str, Any]] = None) -> Violation:
        """构建 Violation 对象，动态计算严重程度和预计拒付金额"""
        patient_id = order.get("patient_id", "")
        if not patient_id and context:
            patient_id = context.patient_id

        if related_items is None:
            related_items = (
                self._extract_order_drugs(order) or
                self._extract_order_tests(order)
            )

        metadata = {"source": "default_engine"}
        if meta:
            metadata.update(meta)

        # 动态计算严重程度与预计拒付金额
        severity = self._scorer.compute_severity(rule, order, context)
        estimated_amount = self._scorer.estimate_reject_amount(
            rule, order, severity=severity, context=context
        )

        return Violation(
            rule_id=rule.rule_id,
            rule_name=rule.name,
            rule_type=rule.type,
            order_id=order.get("order_id", ""),
            patient_id=patient_id,
            severity=severity,
            message=rule.violation_msg,
            suggestion=rule.suggestion,
            estimated_reject_amount=estimated_amount,
            related_items=related_items,
            metadata=metadata,
        )

    # ------------------------------------------------------------------ #
    #  查询接口                                                            #
    # ------------------------------------------------------------------ #

    def get_rule_count(self) -> int:
        """获取已加载规则总数"""
        return sum(len(rs.get_enabled_rules()) for rs in self.rule_sets)

    def get_rules_by_type(self, rule_type: RuleType) -> List[Rule]:
        """获取指定类型的规则"""
        result = []
        for rule_set in self.rule_sets:
            result.extend(rule_set.get_rules_by_type(rule_type))
        return result

    def list_all_rules(self) -> List[Rule]:
        """返回所有已加载的启用规则"""
        result = []
        for rs in self.rule_sets:
            result.extend(rs.get_enabled_rules())
        return result

    def clear_rules(self) -> None:
        """清空所有已加载规则"""
        self.rule_sets.clear()
        logger.info("已清空所有规则")
