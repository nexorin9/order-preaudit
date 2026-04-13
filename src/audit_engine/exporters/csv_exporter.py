"""CSV 格式导出器"""

import csv
from pathlib import Path
from typing import List


def export_csv(violations: List, output_path: str) -> None:
    """将违规记录导出为 CSV 格式

    Args:
        violations: 违规记录列表
        output_path: 输出文件路径
    """
    if not violations:
        # 即使没有违规也创建文件（保留表头）
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "规则ID", "规则名称", "规则类型", "医嘱ID", "患者ID",
                "严重程度", "违规信息", "修改建议", "预计拒付金额", "关联项目"
            ])
        return

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # 写入表头
        writer.writerow([
            "规则ID", "规则名称", "规则类型", "医嘱ID", "患者ID",
            "严重程度", "违规信息", "修改建议", "预计拒付金额", "关联项目"
        ])
        # 写入数据
        for v in violations:
            writer.writerow([
                v.rule_id,
                v.rule_name,
                v.rule_type.value if hasattr(v.rule_type, "value") else v.rule_type,
                v.order_id,
                v.patient_id,
                v.severity.value if hasattr(v.severity, "value") else v.severity,
                v.message,
                v.suggestion or "",
                f"{v.estimated_reject_amount:.2f}" if v.estimated_reject_amount else "",
                "|".join(v.related_items) if v.related_items else "",
            ])