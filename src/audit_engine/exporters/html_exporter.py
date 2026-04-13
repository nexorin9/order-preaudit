"""HTML 格式导出器"""

import datetime
from typing import List


def export_html(violations: List, output_path: str, title: str = "医嘱审核报告") -> None:
    """将违规记录导出为 HTML 可打印报告

    Args:
        violations: 违规记录列表
        output_path: 输出文件路径
        title: 报告标题
    """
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

    # 生成违规行 HTML
    violation_rows = ""
    for v in violations:
        sev = v.severity.value if hasattr(v.severity, "value") else v.severity
        sev_label = {"critical": "严重", "warning": "警告", "info": "提示"}.get(sev, sev)
        sev_class = f"severity-{sev}"

        related = "|".join(v.related_items) if v.related_items else "-"
        amount = f"¥{v.estimated_reject_amount:.2f}" if v.estimated_reject_amount else "-"

        violation_rows += f"""
        <tr class="{sev_class}">
            <td>{v.rule_id}</td>
            <td>{v.rule_name}</td>
            <td>{v.rule_type.value if hasattr(v.rule_type, "value") else v.rule_type}</td>
            <td>{v.order_id}</td>
            <td>{v.patient_id}</td>
            <td><span class="badge {sev_class}">{sev_label}</span></td>
            <td>{v.message}</td>
            <td>{v.suggestion or "-"}</td>
            <td>{amount}</td>
            <td>{related}</td>
        </tr>"""

    # 表格内容
    empty_msg = '<tr><td colspan="10" style="text-align:center;color:#666;">未发现违规记录</td></tr>'
    table_body = violation_rows if violation_rows else empty_msg

    # 生成时间
    gen_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html = (
        '<!DOCTYPE html>\n'
        '<html lang="zh-CN">\n'
        '<head>\n'
        '    <meta charset="UTF-8">\n'
        '    <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        '    <title>' + title + '</title>\n'
        '    <style>\n'
        '        * { margin: 0; padding: 0; box-sizing: border-box; }\n'
        '        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Microsoft YaHei", sans-serif; padding: 20px; color: #333; line-height: 1.5; }\n'
        '        h1 { color: #1a1a1a; margin-bottom: 20px; padding-bottom: 10px; border-bottom: 2px solid #0066cc; }\n'
        '        .summary { display: flex; gap: 20px; margin-bottom: 30px; flex-wrap: wrap; }\n'
        '        .summary-card { background: #f5f5f5; padding: 15px 25px; border-radius: 8px; min-width: 120px; }\n'
        '        .summary-card .label { font-size: 12px; color: #666; text-transform: uppercase; }\n'
        '        .summary-card .value { font-size: 28px; font-weight: bold; color: #333; }\n'
        '        .summary-card.critical .value { color: #dc3545; }\n'
        '        .summary-card.warning .value { color: #ffc107; }\n'
        '        .summary-card.info .value { color: #17a2b8; }\n'
        '        .summary-card.amount .value { color: #dc3545; }\n'
        '        table { width: 100%; border-collapse: collapse; font-size: 13px; }\n'
        '        th { background: #0066cc; color: white; padding: 12px 8px; text-align: left; font-weight: 500; }\n'
        '        td { padding: 10px 8px; border-bottom: 1px solid #eee; }\n'
        '        tr:hover { background: #f8f9fa; }\n'
        '        .severity-critical td { background: #fff5f5; }\n'
        '        .severity-warning td { background: #fffbf0; }\n'
        '        .severity-info td { background: #f0f9ff; }\n'
        '        .badge { padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; }\n'
        '        .badge.severity-critical { background: #dc3545; color: white; }\n'
        '        .badge.severity-warning { background: #ffc107; color: #333; }\n'
        '        .badge.severity-info { background: #17a2b8; color: white; }\n'
        '        .footer { margin-top: 30px; padding-top: 15px; border-top: 1px solid #eee; font-size: 12px; color: #666; text-align: center; }\n'
        '        @media print { body { padding: 0; } .summary-card { border: 1px solid #ddd; } }\n'
        '    </style>\n'
        '</head>\n'
        '<body>\n'
        '    <h1>' + title + '</h1>\n'
        '    <div class="summary">\n'
        '        <div class="summary-card">\n'
        '            <div class="label">违规总数</div>\n'
        '            <div class="value">' + str(len(violations)) + '</div>\n'
        '        </div>\n'
        '        <div class="summary-card critical">\n'
        '            <div class="label">严重</div>\n'
        '            <div class="value">' + str(critical_count) + '</div>\n'
        '        </div>\n'
        '        <div class="summary-card warning">\n'
        '            <div class="label">警告</div>\n'
        '            <div class="value">' + str(warning_count) + '</div>\n'
        '        </div>\n'
        '        <div class="summary-card info">\n'
        '            <div class="label">提示</div>\n'
        '            <div class="value">' + str(info_count) + '</div>\n'
        '        </div>\n'
        '        <div class="summary-card amount">\n'
        '            <div class="label">预计拒付</div>\n'
        '            <div class="value">¥' + f"{total_amount:.2f}" + '</div>\n'
        '        </div>\n'
        '    </div>\n'
        '    <table>\n'
        '        <thead>\n'
        '            <tr>\n'
        '                <th>规则ID</th>\n'
        '                <th>规则名称</th>\n'
        '                <th>规则类型</th>\n'
        '                <th>医嘱ID</th>\n'
        '                <th>患者ID</th>\n'
        '                <th>严重程度</th>\n'
        '                <th>违规信息</th>\n'
        '                <th>修改建议</th>\n'
        '                <th>预计拒付</th>\n'
        '                <th>关联项目</th>\n'
        '            </tr>\n'
        '        </thead>\n'
        '        <tbody>\n'
        + table_body + '\n'
        '        </tbody>\n'
        '    </table>\n'
        '    <div class="footer">\n'
        '        生成时间: ' + gen_time + '\n'
        '    </div>\n'
        '</body>\n'
        '</html>'
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)