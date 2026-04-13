"""医嘱预审规则解析模块"""

from .models import Rule, RuleSet, AuditContext, Violation, RuleType, Severity
from .exceptions import RuleParseError
from .excel_reader import ExcelRuleReader
from .json_loader import JsonRuleLoader
from .yaml_loader import YamlRuleLoader
from .order_models import (
    BaseOrder, OutpatientPrescription, InpatientOrder, LabOrder, ExamOrder,
    DrugItem, LabItem, ExamItem, OrderType, OrderStatus,
    from_csv, from_json, to_csv, to_json
)

__all__ = [
    # 规则模型
    "Rule", "RuleSet", "AuditContext", "Violation", "RuleType", "Severity",
    "RuleParseError", "ExcelRuleReader", "JsonRuleLoader", "YamlRuleLoader",
    "load_rules",
    # 医嘱模型
    "BaseOrder", "OutpatientPrescription", "InpatientOrder", "LabOrder", "ExamOrder",
    "DrugItem", "LabItem", "ExamItem", "OrderType", "OrderStatus",
    "from_csv", "from_json", "to_csv", "to_json",
]


def load_rules(filepath: str, **kwargs) -> RuleSet:
    """
    统一的规则加载工厂函数，根据文件扩展名自动选择解析器。

    :param filepath: 规则文件路径（支持 .json, .yaml, .yml, .xlsx, .xls）
    :param kwargs: 传递给具体解析器的额外参数
    :return: RuleSet
    :raises RuleParseError: 文件格式不支持或解析失败时抛出
    """
    from pathlib import Path
    path = Path(filepath)
    suffix = path.suffix.lower()

    if suffix == ".json":
        loader = JsonRuleLoader()
        return loader.load(filepath, **kwargs)
    elif suffix in (".yaml", ".yml"):
        loader = YamlRuleLoader()
        return loader.load(filepath, **kwargs)
    elif suffix in (".xlsx", ".xls"):
        loader = ExcelRuleReader()
        return loader.read(filepath, **kwargs)
    else:
        raise RuleParseError(f"不支持的文件格式：{suffix}（支持 .json, .yaml, .yml, .xlsx, .xls）")