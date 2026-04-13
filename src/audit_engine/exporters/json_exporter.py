"""JSON 格式导出器"""

import json
from pathlib import Path
from typing import List, Dict, Any


def export_json(violations: List, output_path: str, include_summary: bool = True) -> None:
    """将违规记录导出为 JSON 格式

    Args:
        violations: 违规记录列表
        output_path: 输出文件路径
        include_summary: 是否包含汇总统计
    """
    # 转换为字典
    violation_dicts = []
    for v in violations:
        if hasattr(v, "to_dict"):
            violation_dicts.append(v.to_dict())
        else:
            violation_dicts.append(v)

    if include_summary:
        # 计算汇总统计
        critical_count = sum(
            1 for v in violations
            if (v.severity.value if hasattr(v.severity, "value") else v.severity) == "critical"
        )
        warning_count = sum(
            1 for v in violations
            if (v.severity.value if hasattr(v.severity, "value") else v.severity) == "warning"
        )
        info_count = sum(
            1 for v in violations
            if (v.severity.value if hasattr(v.severity, "value") else v.severity) == "info"
        )
        total_amount = sum(
            v.estimated_reject_amount or 0
            for v in violations
        )

        output = {
            "summary": {
                "total_violations": len(violations),
                "critical_count": critical_count,
                "warning_count": warning_count,
                "info_count": info_count,
                "estimated_reject_amount": total_amount,
            },
            "violations": violation_dicts,
        }
    else:
        output = violation_dicts

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)