"""规则数据模型"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum


class RuleType(Enum):
    """规则类型枚举"""
    DRUG_INTERACTION = "drug_interaction"           # 抗生素联用
    TEST_MUTUAL_EXCLUSION = "test_mutual_exclusion"  # 检验项目互斥
    INDICATION_CHECK = "indication_check"           # 适应症检查
    DOSAGE_LIMIT = "dosage_limit"                  # 剂量限制
    UNKNOWN = "unknown"


class Severity(Enum):
    """违规严重程度"""
    CRITICAL = "critical"  # 严重违规
    WARNING = "warning"   # 警告
    INFO = "info"         # 提示


@dataclass
class Rule:
    """单条审核规则"""
    rule_id: str
    type: RuleType
    name: str
    condition: Dict[str, Any]
    violation_msg: str
    suggestion: str
    severity: Severity = Severity.WARNING
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Rule":
        """从字典创建Rule对象"""
        rule_type_str = data.get("type", "unknown")
        try:
            rule_type = RuleType(rule_type_str)
        except ValueError:
            rule_type = RuleType.UNKNOWN

        severity_str = data.get("severity", "warning")
        try:
            severity = Severity(severity_str)
        except ValueError:
            severity = Severity.WARNING

        return cls(
            rule_id=data.get("rule_id", ""),
            type=rule_type,
            name=data.get("name", ""),
            condition=data.get("condition", {}),
            violation_msg=data.get("violation_msg", ""),
            suggestion=data.get("suggestion", ""),
            severity=severity,
            enabled=data.get("enabled", True),
            metadata=data.get("metadata", {})
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "rule_id": self.rule_id,
            "type": self.type.value,
            "name": self.name,
            "condition": self.condition,
            "violation_msg": self.violation_msg,
            "suggestion": self.suggestion,
            "severity": self.severity.value,
            "enabled": self.enabled,
            "metadata": self.metadata
        }


@dataclass
class RuleSet:
    """规则集"""
    name: str
    version: str
    description: str
    rules: List[Rule] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_rule(self, rule: Rule) -> None:
        """添加规则"""
        self.rules.append(rule)

    def get_rules_by_type(self, rule_type: RuleType) -> List[Rule]:
        """按类型获取规则"""
        return [r for r in self.rules if r.type == rule_type and r.enabled]

    def get_enabled_rules(self) -> List[Rule]:
        """获取所有启用的规则"""
        return [r for r in self.rules if r.enabled]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "rules": [r.to_dict() for r in self.rules],
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RuleSet":
        """从字典创建RuleSet对象"""
        rules = [Rule.from_dict(r) for r in data.get("rules", [])]
        return cls(
            name=data.get("name", ""),
            version=data.get("version", ""),
            description=data.get("description", ""),
            rules=rules,
            metadata=data.get("metadata", {})
        )


@dataclass
class Violation:
    """违规结果"""
    rule_id: str
    rule_name: str
    rule_type: RuleType
    order_id: str
    patient_id: str
    severity: Severity
    message: str
    suggestion: str
    estimated_reject_amount: Optional[float] = None
    related_items: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "rule_type": self.rule_type.value,
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "severity": self.severity.value,
            "message": self.message,
            "suggestion": self.suggestion,
            "estimated_reject_amount": self.estimated_reject_amount,
            "related_items": self.related_items,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Violation":
        """从字典创建Violation对象"""
        try:
            rule_type = RuleType(data.get("rule_type", "unknown"))
        except ValueError:
            rule_type = RuleType.UNKNOWN

        try:
            severity = Severity(data.get("severity", "warning"))
        except ValueError:
            severity = Severity.WARNING

        return cls(
            rule_id=data.get("rule_id", ""),
            rule_name=data.get("rule_name", ""),
            rule_type=rule_type,
            order_id=data.get("order_id", ""),
            patient_id=data.get("patient_id", ""),
            severity=severity,
            message=data.get("message", ""),
            suggestion=data.get("suggestion", ""),
            estimated_reject_amount=data.get("estimated_reject_amount"),
            related_items=data.get("related_items", []),
            metadata=data.get("metadata", {})
        )


@dataclass
class AuditContext:
    """审核上下文"""
    patient_id: str
    patient_type: str  # outpatient, inpatient
    department: str
    doctor_id: str
    visit_date: str
    additional_info: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "patient_id": self.patient_id,
            "patient_type": self.patient_type,
            "department": self.department,
            "doctor_id": self.doctor_id,
            "visit_date": self.visit_date,
            "additional_info": self.additional_info
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuditContext":
        """从字典创建AuditContext对象"""
        return cls(
            patient_id=data.get("patient_id", ""),
            patient_type=data.get("patient_type", "outpatient"),
            department=data.get("department", ""),
            doctor_id=data.get("doctor_id", ""),
            visit_date=data.get("visit_date", ""),
            additional_info=data.get("additional_info", {})
        )