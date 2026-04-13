"""规则类型处理器包

每种规则类型对应一个独立的 Handler 类，均实现
``match(rule, order, context) -> Optional[Violation]`` 接口。

使用方式::

    from src.audit_engine.handlers import register_all_handlers

    engine = AuditEngine()
    register_all_handlers(engine)
"""

from .drug_interaction_handler import DrugInteractionHandler
from .test_mutual_exclusion_handler import TestMutualExclusionHandler
from .indication_handler import IndicationHandler
from .dosage_handler import DosageHandler

from ...rule_parser.models import RuleType


def register_all_handlers(engine) -> None:
    """向 AuditEngine 注册全部内置处理器"""
    engine.register_handler(RuleType.DRUG_INTERACTION, DrugInteractionHandler())
    engine.register_handler(RuleType.TEST_MUTUAL_EXCLUSION, TestMutualExclusionHandler())
    engine.register_handler(RuleType.INDICATION_CHECK, IndicationHandler())
    engine.register_handler(RuleType.DOSAGE_LIMIT, DosageHandler())


__all__ = [
    "DrugInteractionHandler",
    "TestMutualExclusionHandler",
    "IndicationHandler",
    "DosageHandler",
    "register_all_handlers",
]
