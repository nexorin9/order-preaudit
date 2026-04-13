"""FastAPI 应用"""

import sys
import os
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# 将项目根目录加入 Python 路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.audit_engine import AuditEngine
from src.audit_engine.handlers import register_all_handlers
from src.rule_parser.models import Rule, Violation

# ------------------------------------------------------------------ #
# 请求/响应模型                                                          #
# ------------------------------------------------------------------ #


class AuditRequest(BaseModel):
    """医嘱审核请求"""

    order: dict = Field(..., description="医嘱数据字典")
    rules_path: Optional[str] = Field(None, description="规则文件/目录路径")


class BatchAuditRequest(BaseModel):
    """批量审核请求"""

    orders: List[dict] = Field(..., description="医嘱数据列表")
    rules_path: Optional[str] = Field(None, description="规则文件/目录路径")


class RuleInfo(BaseModel):
    """规则信息"""

    rule_id: str
    type: str
    condition: dict
    violation_msg: str
    suggestion: str
    enabled: bool


class ViolationInfo(BaseModel):
    """违规信息"""

    rule_id: str
    rule_type: str
    violation_msg: str
    suggestion: str
    severity: str
    estimated_reject_amount: Optional[float] = None


class AuditResponse(BaseModel):
    """审核响应"""

    order_id: Optional[str] = None
    has_violations: bool
    violations: List[ViolationInfo]
    total_violations: int


class BatchAuditResponse(BaseModel):
    """批量审核响应"""

    results: List[AuditResponse]
    total_orders: int
    total_violations: int


class RulesResponse(BaseModel):
    """规则列表响应"""

    rules: List[RuleInfo]
    total: int


# ------------------------------------------------------------------ #
# FastAPI 应用                                                          #
# ------------------------------------------------------------------ #

app = FastAPI(
    title="医嘱预审拦截系统 API",
    description="提供医嘱审核、规则查询等 REST API 接口",
    version="1.0.0",
)

# CORS 配置（允许本地 Web UI 调用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局审核引擎实例
_engine: Optional[AuditEngine] = None


def normalize_order(order: dict) -> dict:
    """规范化医嘱数据：
    1. 将 drugs_or_items JSON 字符串解析为 Python 对象
    2. 将结果放入 drugs 字段（供审核引擎 _extract_order_drugs 使用）
    """
    normalized = dict(order)
    drugs_or_items = normalized.get("drugs_or_items")
    if isinstance(drugs_or_items, str):
        import json as _json

        try:
            parsed = _json.loads(drugs_or_items)
        except Exception:
            parsed = []
        # 放入 drugs 字段供引擎使用
        normalized["drugs"] = parsed
        del normalized["drugs_or_items"]
    elif isinstance(drugs_or_items, list):
        # 已是列表，直接复制到 drugs
        normalized["drugs"] = drugs_or_items
    return normalized


def get_engine() -> AuditEngine:
    """获取或初始化审核引擎"""
    global _engine
    if _engine is None:
        _engine = AuditEngine()
        register_all_handlers(_engine)
        # 默认加载 data/rules/ 目录下的规则
        rules_dir = project_root / "data" / "rules"
        if rules_dir.exists():
            _engine.load_rules_from_dir(str(rules_dir))
    return _engine


# ------------------------------------------------------------------ #
# API 路由                                                             #
# ------------------------------------------------------------------ #


@app.get("/")
async def root():
    """服务健康检查"""
    return {"status": "ok", "service": "医嘱预审拦截系统 API", "version": "1.0.0"}


@app.get("/rules", response_model=RulesResponse)
async def list_rules():
    """获取所有已加载的规则列表"""
    engine = get_engine()
    all_rules: List[Rule] = []
    for rule_set in engine.rule_sets:
        all_rules.extend(rule_set.get_enabled_rules())

    rules_info = [
        RuleInfo(
            rule_id=r.rule_id,
            type=r.type.value if hasattr(r.type, "value") else str(r.type),
            condition=r.condition,
            violation_msg=r.violation_msg,
            suggestion=r.suggestion,
            enabled=r.enabled,
        )
        for r in all_rules
    ]
    return RulesResponse(rules=rules_info, total=len(rules_info))


@app.post("/audit", response_model=AuditResponse)
async def audit_order(req: AuditRequest):
    """审核单条医嘱"""
    engine = get_engine()

    # 如果指定了规则路径，则重新加载规则
    if req.rules_path:
        engine_temp = AuditEngine()
        register_all_handlers(engine_temp)
        rules_path = project_root / req.rules_path
        if rules_path.is_dir():
            engine_temp.load_rules_from_dir(str(rules_path))
        elif rules_path.is_file():
            engine_temp.load_rules(str(rules_path))
        engine = engine_temp

    try:
        order = normalize_order(req.order)
        violations = engine.audit_order(order)
        return AuditResponse(
            order_id=req.order.get("order_id") or req.order.get("prescription_id"),
            has_violations=len(violations) > 0,
            violations=[
                ViolationInfo(
                    rule_id=v.rule_id,
                    rule_type=v.rule_type.value if hasattr(v.rule_type, "value") else str(v.rule_type),
                    violation_msg=v.message,
                    suggestion=v.suggestion,
                    severity=v.severity.value if hasattr(v.severity, "value") else str(v.severity),
                    estimated_reject_amount=v.estimated_reject_amount,
                )
                for v in violations
            ],
            total_violations=len(violations),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"审核失败: {str(e)}")


@app.post("/audit/batch", response_model=BatchAuditResponse)
async def audit_batch(req: BatchAuditRequest):
    """批量审核医嘱"""
    engine = get_engine()

    # 如果指定了规则路径，则重新加载规则
    if req.rules_path:
        engine_temp = AuditEngine()
        register_all_handlers(engine_temp)
        rules_path = project_root / req.rules_path
        if rules_path.is_dir():
            engine_temp.load_rules_from_dir(str(rules_path))
        elif rules_path.is_file():
            engine_temp.load_rules(str(rules_path))
        engine = engine_temp

    try:
        orders = [normalize_order(o) for o in req.orders]
        all_violations = engine.audit_batch(orders)

        # 按 order_id 分组
        violations_by_order: dict = {}
        for v in all_violations:
            oid = v.order_id or "unknown"
            violations_by_order.setdefault(oid, []).append(v)

        total_violations = len(all_violations)

        results = []
        for order in orders:
            order_id = order.get("order_id") or order.get("prescription_id")
            violations = violations_by_order.get(order_id, [])
            results.append(
                AuditResponse(
                    order_id=order_id,
                    has_violations=len(violations) > 0,
                    violations=[
                        ViolationInfo(
                            rule_id=v.rule_id,
                            rule_type=v.rule_type.value if hasattr(v.rule_type, "value") else str(v.rule_type),
                            violation_msg=v.message,
                            suggestion=v.suggestion,
                            severity=v.severity.value if hasattr(v.severity, "value") else str(v.severity),
                            estimated_reject_amount=v.estimated_reject_amount,
                        )
                        for v in violations
                    ],
                    total_violations=len(violations),
                )
            )

        return BatchAuditResponse(
            results=results,
            total_orders=len(req.orders),
            total_violations=total_violations,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量审核失败: {str(e)}")
