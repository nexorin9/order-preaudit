"""审核上下文管理器"""

from typing import Optional, Dict, Any
from contextlib import contextmanager

from ..rule_parser.models import AuditContext


class AuditContextHolder:
    """审核上下文持有器（线程安全）"""

    _local = None  # 会在线程化环境中设置为 threading.local()

    def __init__(self):
        self._context_stack: list = []

    def push_context(self, context: AuditContext) -> None:
        """压入审核上下文"""
        self._context_stack.append(context)

    def pop_context(self) -> Optional[AuditContext]:
        """弹出审核上下文"""
        if self._context_stack:
            return self._context_stack.pop()
        return None

    def get_current_context(self) -> Optional[AuditContext]:
        """获取当前上下文"""
        if self._context_stack:
            return self._context_stack[-1]
        return None

    def clear(self) -> None:
        """清空上下文栈"""
        self._context_stack.clear()

    @contextmanager
    def scoped_context(self, context: AuditContext):
        """上下文作用域管理器"""
        self.push_context(context)
        try:
            yield context
        finally:
            self.pop_context()

    def create_context(
        self,
        patient_id: str,
        patient_type: str = "outpatient",
        department: str = "",
        doctor_id: str = "",
        visit_date: str = "",
        **kwargs
    ) -> AuditContext:
        """创建审核上下文（便捷方法）"""
        return AuditContext(
            patient_id=patient_id,
            patient_type=patient_type,
            department=department,
            doctor_id=doctor_id,
            visit_date=visit_date,
            additional_info=kwargs
        )