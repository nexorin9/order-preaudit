"""JSON 格式医保审核规则文件解析器

支持读写 JSON 格式的规则文件，供 CLI 工具调用和规则动态增删查改。
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
import logging

from .models import Rule, RuleSet
from .exceptions import RuleParseError

logger = logging.getLogger(__name__)


class JsonRuleLoader:
    """
    JSON 格式医保审核规则文件解析器。

    支持：
    - 加载 JSON 规则文件为 RuleSet
    - 保存 RuleSet 为 JSON 文件
    - 追加规则到现有规则集
    """

    def load(self, filepath: str, ruleset_name: Optional[str] = None,
             version: Optional[str] = None) -> RuleSet:
        """
        读取 JSON 规则文件，返回 RuleSet。

        :param filepath: JSON 文件路径
        :param ruleset_name: 规则集名称（默认使用文件中的 name 或文件名）
        :param version: 规则集版本号（默认使用文件中的 version）
        :raises RuleParseError: 文件不存在或格式不合法时抛出
        :return: RuleSet
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")
        if path.suffix.lower() != ".json":
            raise RuleParseError(f"不支持的文件格式：{path.suffix}（需要 .json）")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise RuleParseError(f"JSON 解析失败：{e}")

        if not isinstance(data, dict):
            raise RuleParseError("JSON 根对象必须是字典（包含 rules 数组）")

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
            raise RuleParseError("JSON 格式不正确：需要包含 rules 数组或单条规则")

        # 解析规则
        rules = []
        for i, rule_data in enumerate(rules_data, start=1):
            if not isinstance(rule_data, dict):
                logger.warning("第 %d 条规则格式不正确，跳过", i)
                continue
            try:
                rule = Rule.from_dict(rule_data)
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
             indent: int = 2, ensure_ascii: bool = False) -> None:
        """
        将 RuleSet 保存为 JSON 文件。

        :param rule_set: 规则集对象
        :param filepath: 保存路径
        :param indent: JSON 缩进空格数
        :param ensure_ascii: 是否转义非 ASCII 字符
        :raises RuleParseError: 保存失败时抛出
        """
        path = Path(filepath)
        try:
            # 确保父目录存在
            path.parent.mkdir(parents=True, exist_ok=True)

            data = rule_set.to_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=indent, ensure_ascii=ensure_ascii)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已保存 %d 条规则到 %s", len(rule_set.rules), path)

    def _ensure_rule_dict(self, rule) -> dict:
        """确保 rule 是字典格式"""
        if isinstance(rule, Rule):
            return rule.to_dict()
        elif isinstance(rule, dict):
            return rule
        else:
            raise RuleParseError(f"规则格式不正确：需要 dict 或 Rule，实际 {type(rule)}")

    def append_rule(self, rule, filepath: str) -> None:
        """
        追加单条规则到 JSON 文件。

        如果文件不存在，则创建新文件（包含规则集外包装）。
        如果文件已存在且包含 rules 数组，则追加到数组。

        :param rule: 规则对象或字典
        :param filepath: JSON 文件路径
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)
        rule_dict = self._ensure_rule_dict(rule)

        if path.exists():
            # 读取现有文件
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except json.JSONDecodeError as e:
                raise RuleParseError(f"现有文件 JSON 解析失败：{e}")

            if not isinstance(data, dict) or "rules" not in data:
                raise RuleParseError("现有文件不是有效的规则集格式（需要包含 rules 数组）")

            # 追加规则
            data["rules"].append(rule_dict)
            data["version"] = data.get("version", "1.0.0")

            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            except (OSError, IOError) as e:
                raise RuleParseError(f"保存规则文件失败：{e}")

            logger.info("已追加规则 %s 到 %s", rule_dict.get("rule_id"), path)
        else:
            # 创建新文件
            ruleset = RuleSet(
                name=path.stem,
                version="1.0.0",
                description=f"从 {path.name} 创建",
                rules=[Rule.from_dict(rule_dict)]
            )
            self.save(ruleset, filepath)

    def remove_rule(self, rule_id: str, filepath: str) -> bool:
        """
        从 JSON 文件中删除指定规则。

        :param rule_id: 要删除的规则 ID
        :param filepath: JSON 文件路径
        :return: 是否成功删除
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise RuleParseError(f"JSON 解析失败：{e}")

        if not isinstance(data, dict) or "rules" not in data:
            raise RuleParseError("文件不是有效的规则集格式")

        original_count = len(data["rules"])
        data["rules"] = [r for r in data["rules"] if r.get("rule_id") != rule_id]

        if len(data["rules"]) == original_count:
            logger.warning("未找到规则 ID：%s", rule_id)
            return False

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已从 %s 删除规则 %s", path, rule_id)
        return True

    def update_rule(self, rule, filepath: str) -> bool:
        """
        更新 JSON 文件中的指定规则。

        :param rule: 更新后的规则对象或字典
        :param filepath: JSON 文件路径
        :return: 是否成功更新
        :raises RuleParseError: 操作失败时抛出
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")

        rule_dict = self._ensure_rule_dict(rule)
        rule_id = rule_dict.get("rule_id")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise RuleParseError(f"JSON 解析失败：{e}")

        if not isinstance(data, dict) or "rules" not in data:
            raise RuleParseError("文件不是有效的规则集格式")

        found = False
        for i, r in enumerate(data["rules"]):
            if r.get("rule_id") == rule_id:
                data["rules"][i] = rule_dict
                found = True
                break

        if not found:
            logger.warning("未找到规则 ID：%s", rule_id)
            return False

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except (OSError, IOError) as e:
            raise RuleParseError(f"保存规则文件失败：{e}")

        logger.info("已更新 %s 中的规则 %s", path, rule_id)
        return True