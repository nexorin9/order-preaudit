"""Excel 格式医保审核规则文件解析器

Excel 文件格式约定（每种规则类型一个 Sheet，或单 Sheet 带 type 列）：
必需列：rule_id, type, name, violation_msg, suggestion
可选列：severity, enabled, condition_*（以 condition_ 开头的列会合并到 condition 字典中）
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
import logging

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

from .models import Rule, RuleSet, RuleType, Severity
from .exceptions import RuleParseError

logger = logging.getLogger(__name__)

# Excel 列名映射（支持中英文列名）
COLUMN_ALIASES: Dict[str, str] = {
    # 英文
    "rule_id": "rule_id",
    "id": "rule_id",
    "type": "type",
    "rule_type": "type",
    "name": "name",
    "rule_name": "name",
    "violation_msg": "violation_msg",
    "violation_message": "violation_msg",
    "message": "violation_msg",
    "suggestion": "suggestion",
    "severity": "severity",
    "enabled": "enabled",
    # 中文
    "规则编号": "rule_id",
    "规则ID": "rule_id",
    "类型": "type",
    "规则类型": "type",
    "名称": "name",
    "规则名称": "name",
    "违规提示": "violation_msg",
    "违规信息": "violation_msg",
    "修改建议": "suggestion",
    "建议": "suggestion",
    "严重程度": "severity",
    "是否启用": "enabled",
    "启用": "enabled",
}

# 规则类型中文别名
RULE_TYPE_ALIASES: Dict[str, str] = {
    "drug_interaction": "drug_interaction",
    "抗生素联用": "drug_interaction",
    "药物相互作用": "drug_interaction",
    "联用禁忌": "drug_interaction",
    "test_mutual_exclusion": "test_mutual_exclusion",
    "检验互斥": "test_mutual_exclusion",
    "检验项目互斥": "test_mutual_exclusion",
    "indication_check": "indication_check",
    "适应症检查": "indication_check",
    "适应症": "indication_check",
    "超适应症": "indication_check",
    "dosage_limit": "dosage_limit",
    "剂量限制": "dosage_limit",
    "超量": "dosage_limit",
    "超剂量": "dosage_limit",
}


def _normalize_col(col: str) -> str:
    """将列名标准化为内部字段名"""
    col_stripped = str(col).strip()
    return COLUMN_ALIASES.get(col_stripped, col_stripped.lower())


def _normalize_rule_type(raw: str) -> str:
    """将规则类型文本标准化"""
    raw = str(raw).strip()
    return RULE_TYPE_ALIASES.get(raw, raw)


def _parse_bool(val: Any) -> bool:
    """解析布尔值（支持 True/False/1/0/"是"/"否" 等）"""
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    s = str(val).strip().lower()
    return s in ("true", "1", "yes", "是", "启用", "y")


def _row_to_rule(row: Dict[str, Any], row_num: int) -> Rule:
    """
    将一行数据（已标准化列名）转换为 Rule 对象。
    row 的 key 已经过 _normalize_col 处理。
    condition_* 开头的 key 会被合并为 condition 字典。
    """
    rule_id = str(row.get("rule_id", "")).strip()
    if not rule_id:
        raise RuleParseError(f"第 {row_num} 行缺少 rule_id")

    raw_type = str(row.get("type", "unknown")).strip()
    normalized_type = _normalize_rule_type(raw_type)
    try:
        rule_type = RuleType(normalized_type)
    except ValueError:
        logger.warning("第 %d 行未知规则类型：%s，将使用 UNKNOWN", row_num, raw_type)
        rule_type = RuleType.UNKNOWN

    name = str(row.get("name", "")).strip() or rule_id

    raw_severity = str(row.get("severity", "warning")).strip().lower()
    try:
        severity = Severity(raw_severity)
    except ValueError:
        severity = Severity.WARNING

    enabled_val = row.get("enabled", True)
    enabled = _parse_bool(enabled_val) if enabled_val is not None else True

    violation_msg = str(row.get("violation_msg", "")).strip()
    suggestion = str(row.get("suggestion", "")).strip()

    # 合并 condition_* 列为 condition 字典
    condition: Dict[str, Any] = {}
    # 如果有 condition 字段，先尝试 JSON 解析
    if "condition" in row and row["condition"]:
        raw_cond = str(row["condition"]).strip()
        if raw_cond:
            try:
                condition = json.loads(raw_cond)
            except json.JSONDecodeError:
                condition = {"raw": raw_cond}

    # 再叠加 condition_* 列
    for key, val in row.items():
        if key.startswith("condition_") and val is not None and str(val).strip():
            sub_key = key[len("condition_"):]
            # 尝试将值解析为 JSON（列表或数字），否则保留字符串
            str_val = str(val).strip()
            try:
                condition[sub_key] = json.loads(str_val)
            except (json.JSONDecodeError, ValueError):
                condition[sub_key] = str_val

    return Rule(
        rule_id=rule_id,
        type=rule_type,
        name=name,
        condition=condition,
        violation_msg=violation_msg,
        suggestion=suggestion,
        severity=severity,
        enabled=enabled,
        metadata={}
    )


class ExcelRuleReader:
    """
    Excel 格式医保审核规则文件解析器。

    支持两种 Sheet 模式：
    1. 单 Sheet（含 type 列，混合多种规则类型）
    2. 多 Sheet（每个 Sheet 对应一种规则类型，Sheet 名即为 type 值）

    优先使用 pandas 读取（支持更多格式）；若未安装，回退到 openpyxl。
    """

    def read(self, filepath: str, ruleset_name: Optional[str] = None,
             version: str = "1.0.0") -> RuleSet:
        """
        读取 Excel 规则文件，返回 RuleSet。

        :param filepath: Excel 文件路径（.xlsx 或 .xls）
        :param ruleset_name: 规则集名称（默认使用文件名）
        :param version: 规则集版本号
        :raises RuleParseError: 文件不存在或格式不合法时抛出
        :return: RuleSet
        """
        path = Path(filepath)
        if not path.exists():
            raise RuleParseError(f"规则文件不存在：{filepath}")
        if path.suffix.lower() not in (".xlsx", ".xls", ".xlsm"):
            raise RuleParseError(f"不支持的文件格式：{path.suffix}（需要 .xlsx/.xls）")

        name = ruleset_name or path.stem

        if HAS_PANDAS:
            return self._read_with_pandas(path, name, version)
        elif HAS_OPENPYXL:
            return self._read_with_openpyxl(path, name, version)
        else:
            raise RuleParseError(
                "读取 Excel 需要安装 pandas 或 openpyxl：pip install pandas openpyxl"
            )

    # ------------------------------------------------------------------
    # pandas 实现
    # ------------------------------------------------------------------
    def _read_with_pandas(self, path: Path, name: str, version: str) -> RuleSet:
        """使用 pandas 读取 Excel 文件"""
        ruleset = RuleSet(name=name, version=version, description=f"从 {path.name} 加载")

        xf = pd.ExcelFile(path)
        sheet_names = xf.sheet_names

        for sheet in sheet_names:
            df = pd.read_excel(xf, sheet_name=sheet, dtype=str)
            df = df.where(df.notna(), None)

            # 标准化列名
            df.columns = [_normalize_col(c) for c in df.columns]

            # 如果 Sheet 名本身是规则类型，且无 type 列，则补充 type 列
            sheet_norm = _normalize_rule_type(sheet)
            if "type" not in df.columns:
                df["type"] = sheet_norm

            rules = self._parse_dataframe(df, sheet)
            for r in rules:
                ruleset.add_rule(r)

        logger.info("从 %s 加载 %d 条规则（%d 个 Sheet）",
                    path.name, len(ruleset.rules), len(sheet_names))
        return ruleset

    def _parse_dataframe(self, df: "pd.DataFrame", sheet_name: str):  # noqa: F821
        """解析 DataFrame 返回 Rule 列表"""
        rules = []
        for i, row in enumerate(df.to_dict(orient="records"), start=2):
            # 跳过空行（rule_id 为空）
            if not str(row.get("rule_id") or "").strip():
                continue
            try:
                rule = _row_to_rule(row, i)
                rules.append(rule)
            except RuleParseError as e:
                logger.warning("Sheet '%s' 第 %d 行解析失败：%s", sheet_name, i, e)
        return rules

    # ------------------------------------------------------------------
    # openpyxl 回退实现
    # ------------------------------------------------------------------
    def _read_with_openpyxl(self, path: Path, name: str, version: str) -> RuleSet:
        """使用 openpyxl 读取 Excel 文件（回退方案）"""
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ruleset = RuleSet(name=name, version=version, description=f"从 {path.name} 加载")

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue

            # 第一行为表头
            raw_headers = [str(c) if c is not None else "" for c in rows[0]]
            headers = [_normalize_col(h) for h in raw_headers]

            sheet_norm = _normalize_rule_type(sheet_name)

            for row_num, row_vals in enumerate(rows[1:], start=2):
                row_dict: Dict[str, Any] = dict(zip(headers, row_vals))

                # 跳过空行
                if not str(row_dict.get("rule_id") or "").strip():
                    continue

                # 若无 type 列，用 sheet 名补充
                if "type" not in row_dict or not row_dict["type"]:
                    row_dict["type"] = sheet_norm

                try:
                    rule = _row_to_rule(row_dict, row_num)
                    ruleset.add_rule(rule)
                except RuleParseError as e:
                    logger.warning("Sheet '%s' 第 %d 行解析失败：%s",
                                   sheet_name, row_num, e)

        logger.info("从 %s 加载 %d 条规则", path.name, len(ruleset.rules))
        return ruleset
