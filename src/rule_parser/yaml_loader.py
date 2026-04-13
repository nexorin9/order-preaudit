"""YAML 格式医保审核规则文件解析器

支持读写 YAML 格式的规则文件，提供 YAML ↔ JSON 互转功能。
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
import logging

from .models import Rule, RuleSet, RuleType, Severity
from .exceptions import RuleParseError

logger = logging.getLogger(__name__)


class YamlRuleLoader:
    """
    YAML 格式医保审核规则文件解析器。

    支持：
    - 加载 YAML 规则文件为 RuleSet
    - 保存 RuleSet 为 YAML 文件
    - 与 JSON 格式互转
    """

    # YAML 中规则类型的别名映射
    RULE_TYPE_ALIASES = {
        "抗生素联用": "drug_interaction",
        "drug_interaction": "drug_interaction",
        "检验项目互斥": "test_mutual_exclusion",
        "test_mutual_exclusion": "test_mutual_exclusion",
        "适应症检查": "indication_check",
        "indication_check": "indication_check",
        "剂量限制": "dosage_limit",
        "dosage_limit": "dosage_limit",
    }

    # YAML 中严重程度的别名映射
    SEVERITY_ALIASES = {
        "严重": "critical",
        "critical": "critical",
        "警告": "warning",
        "warning": "warning",
        "提示": "info",
        "info": "info",
    }

    def _normalize_rule_type(self, type_str: str) -> str:
        """规范化规则类型字符串"""
        return self.RULE_TYPE_ALIASES.get(type_str, type_str)

    def _normalize_severity(self, severity_str: str) -> str:
        """规范化严重程度字符串"""
        return self.SEVERITY_ALIASES.get(severity_str, severity_str)

    def _parse_rule(self, rule_data: Dict[str, Any]) -> Optional[Rule]:
        """解析单条规则"""
        if not isinstance(rule_data, dict):
            return None

        # 规范化规则类型
        type_str = rule_data.get("type", "unknown")
        normalized_type = self._normalize_rule_type(type_str)

        # 规范化严重程度
        severity_str = rule_data.get("severity", "warning")
        normalized_severity = self._normalize_severity(severity_str)

        try:
            rule_type = RuleType(normalized_type)
        except ValueError:
            rule_type = RuleType.UNKNOWN

        try:
            severity = Severity(normalized_severity)
        except ValueError:
            severity = Severity.WARNING

        return Rule(
            rule_id=rule_data.get("rule_id", ""),
            type=rule_type,
            name=rule_data.get("name", ""),
            condition=rule_data.get("condition", {}),
            violation_msg=rule_data.get("violation_msg", ""),
            suggestion=rule_data.get("suggestion", ""),
            severity=severity,
            enabled=rule_data.get("enabled", True),
            metadata=rule_data.get("metadata", {})
        )

    def _rule_to_dict(self, rule: Rule) -> Dict[str, Any]:
        """将 Rule 对象转换为字典（用于 YAML 序列化）"""
        return {
            "rule_id": rule.rule_id,
            "type": rule.type.value,
            "name": rule.name,
            "condition": rule.condition,
            "violation_msg": rule.violation_msg,
            "suggestion": rule.suggestion,
            "severity": rule.severity.value,
            "enabled": rule.enabled,
            "metadata": rule.metadata
        }

    def load(self, filepath: str, ruleset_name: Optional[str] = None,
             version: Optional[str] = None) -> RuleSet:
        """
        读取 YAML 规则文件，返回 RuleSet。

        :param filepath: YAML 文件路径
        :param ruleset_name: 规则集名称（默认使用文件中的 name 或文件名）
        :param version: 规则集版本号（默认使用文件中的 version）
        :raises RuleParseError: 文件不存在或格式不合法时抛出
        :return: RuleSet
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")
        if path.suffix.lower() not in (".yaml", ".yml"):
            raise RuleParseError(f"不支持的文件格式：{path.suffix}（需要 .yaml 或 .yml）")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RuleParseError(f"YAML 解析失败：{e}")

        if data is None:
            raise RuleParseError("YAML 文件为空")

        if not isinstance(data, dict):
            raise RuleParseError("YAML 根对象必须是字典（包含 rules 数组）")

        # 如果是纯规则数组格式（无 ruleset 外包装），自动包装
        if "rules" in data and isinstance(data["rules"], list):
            name = ruleset_name or data.get("name", path.stem)
            ver = version or data.get("version", "1.0.0")
            description = data.get("description", f"从 {path.name} 加载")
            rules_data = data["rules"]
            metadata = data.get("metadata", {})
        elif "rule_id" in data or "type" in data:
            # 单条规则格式
            name = ruleset_name or path.stem
            ver = version or "1.0.0"
            description = f"从 {path.name} 加载"
            rules_data = [data]
            metadata = {}
        else:
            raise RuleParseError("YAML 格式不正确：需要包含 rules 数组或单条规则")

        # 解析规则
        rules = []
        for i, rule_data in enumerate(rules_data, start=1):
            if not isinstance(rule_data, dict):
                logger.warning("第 %d 条规则格式不正确，跳过", i)
                continue
            try:
                rule = self._parse_rule(rule_data)
                if rule:
                    rules.append(rule)
            except Exception as e:
                logger.warning("第 %d 条规则解析失败：%s，跳过", i, e)

        # 构建 RuleSet
        ruleset = RuleSet(
            name=name,
            version=ver,
            description=description,
            rules=rules,
            metadata=metadata
        )

        logger.info("从 %s 加载 %d 条规则", path.name, len(rules))
        return ruleset

    def save(self, rule_set: RuleSet, filepath: str,
             default_flow_style: bool = False) -> None:
        """
        将 RuleSet 保存为 YAML 文件。

        :param rule_set: 规则集对象
        :param filepath: 保存路径
        :param default_flow_style: YAML 流式风格（True 多行压缩，False 块状格式）
        :raises RuleParseError: 保存失败时抛出
        """
        path = Path(filepath)
        try:
            # 确保父目录存在
            path.parent.mkdir(parents=True, exist_ok=True)

            data = rule_set.to_dict()
            # 将 RuleType 枚举值转换为字符串
            for rule in data.get("rules", []):
                rule["type"] = rule["type"].value if hasattr(rule["type"], "value") else rule["type"]
                rule["severity"] = rule["severity"].value if hasattr(rule["severity"], "value") else rule["severity"]

            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=default_flow_style,
                         allow_unicode=True, sort_keys=False)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已保存 %d 条规则到 %s", len(rule_set.rules), path)

    def to_json(self, rule_set: RuleSet, indent: int = 2) -> str:
        """
        将 RuleSet 转换为 JSON 字符串。

        :param rule_set: 规则集对象
        :param indent: JSON 缩进空格数
        :return: JSON 格式字符串
        """
        import json
        data = rule_set.to_dict()
        return json.dumps(data, indent=indent, ensure_ascii=False)

    def from_json(self, json_str: str, ruleset_name: Optional[str] = None,
                  version: Optional[str] = None) -> RuleSet:
        """
        从 JSON 字符串创建 RuleSet（用于 YAML → JSON 互转）。

        :param json_str: JSON 格式字符串
        :param ruleset_name: 规则集名称覆盖
        :param version: 版本号覆盖
        :return: RuleSet
        """
        import json
        data = json.loads(json_str)
        name = ruleset_name or data.get("name", "from_json")
        ver = version or data.get("version", "1.0.0")
        description = data.get("description", "从 JSON 转换")
        rules_data = data.get("rules", [])
        metadata = data.get("metadata", {})

        rules = [Rule.from_dict(r) for r in rules_data]
        return RuleSet(
            name=name,
            version=ver,
            description=description,
            rules=rules,
            metadata=metadata
        )

    def append_rule(self, rule: Rule, filepath: str) -> None:
        """
        追加单条规则到 YAML 文件。

        如果文件不存在，则创建新文件（包含规则集外包装）。
        如果文件已存在且包含 rules 数组，则追加到数组。

        :param rule: 规则对象
        :param filepath: YAML 文件路径
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)

        if path.exists():
            # 读取现有文件
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
            except yaml.YAMLError as e:
                raise RuleParseError(f"现有文件 YAML 解析失败：{e}")

            if not isinstance(data, dict) or "rules" not in data:
                raise RuleParseError("现有文件不是有效的规则集格式（需要包含 rules 数组）")

            # 追加规则
            data["rules"].append(self._rule_to_dict(rule))
            data["version"] = data.get("version", "1.0.0")

            try:
                with open(path, "w", encoding="utf-8") as f:
                    yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
            except (OSError, IOError) as e:
                raise RuleParseError(f"保存规则文件失败：{e}")

            logger.info("已追加规则 %s 到 %s", rule.rule_id, path)
        else:
            # 创建新文件
            ruleset = RuleSet(
                name=path.stem,
                version="1.0.0",
                description=f"从 {path.name} 创建",
                rules=[rule]
            )
            self.save(ruleset, filepath)

    def remove_rule(self, rule_id: str, filepath: str) -> bool:
        """
        从 YAML 文件中删除指定规则。

        :param rule_id: 要删除的规则 ID
        :param filepath: YAML 文件路径
        :return: 是否成功删除
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RuleParseError(f"YAML 解析失败：{e}")

        if not isinstance(data, dict) or "rules" not in data:
            raise RuleParseError("文件不是有效的规则集格式")

        original_count = len(data["rules"])
        data["rules"] = [r for r in data["rules"] if r.get("rule_id") != rule_id]

        if len(data["rules"]) == original_count:
            logger.warning("未找到规则 ID：%s", rule_id)
            return False

        try:
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已从 %s 删除规则 %s", path, rule_id)
        return True

    def update_rule(self, rule: Rule, filepath: str) -> bool:
        """
        更新 YAML 文件中的指定规则。

        :param rule: 更新后的规则对象
        :param filepath: YAML 文件路径
        :return: 是否成功更新
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RuleParseError(f"YAML 解析失败：{e}")

        if not isinstance(data, dict) or "rules" not in data:
            raise RuleParseError("文件不是有效的规则集格式")

        found = False
        for i, r in enumerate(data["rules"]):
            if r.get("rule_id") == rule.rule_id:
                data["rules"][i] = self._rule_to_dict(rule)
                found = True
                break

        if not found:
            logger.warning("未找到规则 ID：%s", rule.rule_id)
            return False

        try:
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已更新 %s 中的规则 %s", path, rule.rule_id)
        return True