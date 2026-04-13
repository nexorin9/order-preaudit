#!/usr/bin/env python3
"""医嘱预审拦截系统 - Python CLI 入口

用法:
    python cli.py audit --rules data/rules/ --input data/sample_orders.csv
    python cli.py list-rules --rules data/rules/drug_interaction_rules.json
    python cli.py check-order --rules data/rules/ --order-id ORD20260413003
"""

import argparse
import json
import sys
import csv
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.rule_parser import load_rules, RuleType, Severity
from src.rule_parser.models import Violation
from src.audit_engine import AuditEngine
from src.audit_engine.handlers import register_all_handlers
from src.audit_engine.exporters import export_csv, export_json, export_html

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# 颜色定义
COLOR_RESET = "\033[0m"
COLOR_RED = "\033[91m"
COLOR_YELLOW = "\033[93m"
COLOR_GREEN = "\033[92m"
COLOR_CYAN = "\033[96m"
COLOR_BOLD = "\033[1m"
COLOR_DIM = "\033[2m"

# 严重程度颜色映射
SEVERITY_COLORS = {
    "critical": COLOR_RED,
    "warning": COLOR_YELLOW,
    "info": COLOR_CYAN,
}


def supports_color() -> bool:
    """检查终端是否支持颜色"""
    if not hasattr(sys.stdout, "isatty"):
        return False
    if not sys.stdout.isatty():
        return False
    # Windows
    if sys.platform == "win32":
        import os
        return os.environ.get("TERM") not in (None, "", "dumb")
    return True


USE_COLOR = supports_color()


def color(text: str, color_code: str) -> str:
    """为文本添加颜色"""
    if not USE_COLOR:
        return text
    return f"{color_code}{text}{COLOR_RESET}"


def severity_label(sev: str) -> str:
    """严重程度标签"""
    labels = {"critical": "严重", "warning": "警告", "info": "提示"}
    return labels.get(sev, sev)


def format_violation(v: Violation, verbose: bool = False) -> str:
    """格式化单个违规记录"""
    sev = v.severity.value if isinstance(v.severity, Severity) else v.severity
    sev_color = SEVERITY_COLORS.get(sev, "")
    sev_text = color(f"[{severity_label(sev)}]", sev_color)

    lines = [
        f"  {sev_text} {color(v.rule_name, COLOR_BOLD)}",
        f"    规则ID: {v.rule_id}",
        f"    医嘱ID: {v.order_id} | 患者: {v.patient_id}",
    ]

    if v.related_items:
        lines.append(f"    关联项目: {', '.join(v.related_items)}")

    lines.append(f"    违规信息: {v.message}")

    if v.suggestion:
        lines.append(f"    修改建议: {v.suggestion}")

    if v.estimated_reject_amount is not None:
        amount_color = COLOR_RED if sev == "critical" else COLOR_YELLOW
        lines.append(color(f"    预计拒付: ¥{v.estimated_reject_amount:.2f}", amount_color))

    if verbose and v.metadata:
        lines.append(f"    元数据: {json.dumps(v.metadata, ensure_ascii=False)}")

    return "\n".join(lines)


def format_summary(violations: List[Violation], total_orders: int, elapsed: float) -> str:
    """格式化审核汇总"""
    if not violations:
        return color(f"\n✓ 审核完成，共 {total_orders} 条医嘱，未发现违规", COLOR_GREEN)

    # 按严重程度统计
    critical_count = sum(
        1 for v in violations
        if (v.severity.value if isinstance(v.severity, Severity) else v.severity) == "critical"
    )
    warning_count = sum(
        1 for v in violations
        if (v.severity.value if isinstance(v.severity, Severity) else v.severity) == "warning"
    )
    info_count = sum(
        1 for v in violations
        if (v.severity.value if isinstance(v.severity, Severity) else v.severity) == "info"
    )

    total_amount = sum(
        v.estimated_reject_amount or 0
        for v in violations
    )

    lines = [
        "",
        f"  审核完成，共 {total_orders} 条医嘱，"
        f"{color(str(len(violations)), COLOR_RED)} 条违规",
        f"  严重: {color(str(critical_count), SEVERITY_COLORS['critical'])} | "
        f"警告: {color(str(warning_count), SEVERITY_COLORS['warning'])} | "
        f"提示: {color(str(info_count), SEVERITY_COLORS['info'])}",
    ]

    if total_amount > 0:
        lines.append(color(f"  预计拒付总额: ¥{total_amount:.2f}", COLOR_RED))

    lines.append(f"  耗时: {elapsed:.3f}s")

    return "\n".join(lines)


def load_orders_from_csv(filepath: str) -> List[Dict[str, Any]]:
    """从 CSV 文件加载医嘱数据（支持 drugs_or_items JSON 列）"""
    orders = []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            order = dict(row)
            # 解析 drugs_or_items 列（JSON 格式）
            if "drugs_or_items" in order and order["drugs_or_items"]:
                try:
                    items = json.loads(order["drugs_or_items"])
                    # 转换为引擎期望的格式
                    drugs = []
                    for item in items:
                        if isinstance(item, str):
                            drugs.append({"drug_name": item})
                        elif isinstance(item, dict):
                            drugs.append(item)
                    order["drugs"] = drugs
                except json.JSONDecodeError:
                    order["drugs"] = [{"drug_name": order["drugs_or_items"]}]
            # 删除原始列
            order.pop("drugs_or_items", None)
            orders.append(order)
    return orders


def load_orders_from_json(filepath: str) -> List[Dict[str, Any]]:
    """从 JSON 文件加载医嘱数据"""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data
    elif isinstance(data, dict):
        if "orders" in data:
            return data["orders"]
        return [data]
    return []


def load_orders(filepath: str) -> List[Dict[str, Any]]:
    """根据文件扩展名加载医嘱数据"""
    path = Path(filepath)
    suffix = path.suffix.lower()
    if suffix == ".json":
        return load_orders_from_json(filepath)
    elif suffix == ".csv":
        return load_orders_from_csv(filepath)
    else:
        raise ValueError(f"不支持的医嘱文件格式：{suffix}（支持 .csv, .json）")


# ----------------------------------------------------------------------
# 子命令：audit（批量审核）
# ----------------------------------------------------------------------

def cmd_audit(args: argparse.Namespace) -> int:
    """执行批量审核"""
    import time

    # 初始化引擎
    engine = AuditEngine()
    register_all_handlers(engine)

    # 加载规则
    rules_path = Path(args.rules)
    if rules_path.is_dir():
        count = engine.load_rules_from_dir(str(rules_path))
    else:
        count = engine.load_rules(str(rules_path))

    if count == 0:
        print(color("错误: 未加载到任何规则", COLOR_RED))
        return 1

    if not args.json:
        print(f"已加载 {color(str(count), COLOR_CYAN)} 条规则")

    # 加载医嘱
    try:
        orders = load_orders(args.input)
    except Exception as e:
        if not args.json:
            print(color(f"错误: 无法加载医嘱文件 - {e}", COLOR_RED))
        return 1

    if not orders:
        if not args.json:
            print(color("错误: 医嘱文件为空", COLOR_RED))
        return 1

    if not args.json:
        print(f"正在审核 {color(str(len(orders)), COLOR_CYAN)} 条医嘱...")

    # 执行审核
    start = time.time()
    violations = engine.audit_batch(orders)
    elapsed = time.time() - start

    # 输出汇总（--json 时跳过文本输出）
    if not args.json:
        print(format_summary(violations, len(orders), elapsed))

    # 输出违规明细
    if violations:
        if not args.json:
            print(color("\n" + "=" * 60, COLOR_DIM))
            print(color("违规详情", COLOR_BOLD))
            print(color("=" * 60 + "\n", COLOR_DIM))

            # 按严重程度分组排序
            by_severity = {"critical": [], "warning": [], "info": []}
            for v in violations:
                sev = v.severity.value if isinstance(v.severity, Severity) else v.severity
                by_severity[sev].append(v)

            order_id = None
            for sev_level in ["critical", "warning", "info"]:
                for v in by_severity[sev_level]:
                    if v.order_id != order_id:
                        order_id = v.order_id
                        print(color(f"\n▶ 医嘱 {order_id}（患者: {v.patient_id}）", COLOR_BOLD))
                    print(format_violation(v, verbose=args.verbose))

        # 输出 JSON 格式
        print(json.dumps(
            [v.to_dict() if hasattr(v, "to_dict") else v for v in violations],
            ensure_ascii=False,
            indent=2,
        ))

    # 导出文件
    if args.export:
        export_path = Path(args.export)
        suffix = export_path.suffix.lower()
        try:
            if suffix == ".csv":
                export_csv(violations, str(export_path))
                if not args.json:
                    print(color(f"\n✓ CSV 报告已导出: {export_path}", COLOR_GREEN))
            elif suffix == ".html":
                export_html(violations, str(export_path))
                if not args.json:
                    print(color(f"\n✓ HTML 报告已导出: {export_path}", COLOR_GREEN))
            else:
                export_json(violations, str(export_path))
                if not args.json:
                    print(color(f"\n✓ JSON 报告已导出: {export_path}", COLOR_GREEN))
        except Exception as e:
            if not args.json:
                print(color(f"\n✗ 导出失败: {e}", COLOR_RED))

    return 0


# ----------------------------------------------------------------------
# 子命令：list-rules（列出规则）
# ----------------------------------------------------------------------

def cmd_list_rules(args: argparse.Namespace) -> int:
    """列出所有已加载的规则"""
    engine = AuditEngine()
    register_all_handlers(engine)

    # 加载规则
    rules_path = Path(args.rules)
    if rules_path.is_dir():
        count = engine.load_rules_from_dir(str(rules_path))
    else:
        count = engine.load_rules(str(rules_path))

    if count == 0:
        print(color("未加载到任何规则", COLOR_YELLOW))
        return 0

    print(color(f"\n共 {count} 条规则\n", COLOR_CYAN))

    # 按类型分组显示
    rules_by_type: Dict[str, List] = {}
    for rule in engine.list_all_rules():
        type_name = rule.type.value if isinstance(rule.type, RuleType) else rule.type
        rules_by_type.setdefault(type_name, []).append(rule)

    type_labels = {
        "drug_interaction": "抗生素联用",
        "test_mutual_exclusion": "检验项目互斥",
        "indication_check": "适应症检查",
        "dosage_limit": "剂量限制",
    }

    for type_name, rules in rules_by_type.items():
        label = type_labels.get(type_name, type_name)
        print(color(f"【{label}】({len(rules)} 条)", COLOR_BOLD))
        for rule in rules:
            enabled_mark = color("●", COLOR_GREEN) if rule.enabled else color("○", COLOR_DIM)
            sev = rule.severity.value if isinstance(rule.severity, Severity) else rule.severity
            sev_color = SEVERITY_COLORS.get(sev, "")
            sev_label = color(f"[{severity_label(sev)}]", sev_color)
            print(f"  {enabled_mark} {rule.rule_id} {sev_label} {rule.name}")
            if args.verbose:
                print(f"      条件: {json.dumps(rule.condition, ensure_ascii=False)}")
                if rule.suggestion:
                    print(f"      建议: {rule.suggestion}")
        print()

    # 输出 JSON 格式
    if args.json:
        print(json.dumps(
            [r.to_dict() if hasattr(r, "to_dict") else r for r in engine.list_all_rules()],
            ensure_ascii=False,
            indent=2,
        ))

    return 0


# ----------------------------------------------------------------------
# 子命令：check-order（单条审核）
# ----------------------------------------------------------------------

def cmd_check_order(args: argparse.Namespace) -> int:
    """审核单条医嘱"""
    from src.rule_parser import AuditContext

    # 初始化引擎
    engine = AuditEngine()
    register_all_handlers(engine)

    # 加载规则
    rules_path = Path(args.rules)
    if rules_path.is_dir():
        count = engine.load_rules_from_dir(str(rules_path))
    else:
        count = engine.load_rules(str(rules_path))

    if count == 0:
        print(color("错误: 未加载到任何规则", COLOR_RED))
        return 1

    # 构建单条医嘱
    if args.order_json:
        try:
            order = json.loads(args.order_json)
        except json.JSONDecodeError as e:
            print(color(f"错误: 无效的 JSON 格式 - {e}", COLOR_RED))
            return 1
    elif args.order_id:
        # 从输入文件查找
        try:
            orders = load_orders(args.input or "")
            order = None
            for o in orders:
                if o.get("order_id") == args.order_id:
                    order = o
                    break
            if not order:
                print(color(f"错误: 未找到医嘱 {args.order_id}", COLOR_RED))
                return 1
        except Exception as e:
            print(color(f"错误: 无法加载医嘱文件 - {e}", COLOR_RED))
            return 1
    else:
        print(color("错误: 请提供 --order-json 或 --order-id", COLOR_RED))
        return 1

    # 构建上下文
    context = None
    if args.patient_id or args.department or args.patient_type:
        context = AuditContext(
            patient_id=args.patient_id or order.get("patient_id", ""),
            patient_type=args.patient_type or order.get("patient_type", "outpatient"),
            department=args.department or order.get("department", ""),
            doctor_id=order.get("doctor_id", ""),
            visit_date=order.get("visit_date", ""),
        )

    # 执行审核
    violations = engine.audit_order(order, context)

    # 输出结果
    order_id = order.get("order_id", "?")
    patient_id = order.get("patient_id", "?")
    print(color(f"\n医嘱 {order_id}（患者: {patient_id}）审核结果", COLOR_BOLD))

    if not violations:
        print(color("  ✓ 未发现违规", COLOR_GREEN))
        return 0

    print(color(f"  发现 {len(violations)} 条违规:\n", COLOR_RED))
    for v in violations:
        print(format_violation(v, verbose=args.verbose))

    # 输出 JSON 格式
    if args.json:
        print("\n" + json.dumps(
            [v.to_dict() if hasattr(v, "to_dict") else v for v in violations],
            ensure_ascii=False,
            indent=2,
        ))

    return 1 if violations else 0


# ----------------------------------------------------------------------
# 子命令：add-rule（添加规则）
# ----------------------------------------------------------------------

def cmd_add_rule(args: argparse.Namespace) -> int:
    """添加新规则"""
    from rule_parser import JsonRuleLoader

    rules_path = Path(args.rules)
    if rules_path.is_dir():
        # 使用目录中第一个 JSON 文件
        json_files = list(rules_path.glob("*.json"))
        if not json_files:
            print(color("错误: 规则目录中没有 JSON 文件", COLOR_RED))
            return 1
        rules_file = json_files[0]
    else:
        rules_file = rules_path

    # 构建规则对象
    condition = {}
    if args.condition:
        try:
            condition = json.loads(args.condition)
        except json.JSONDecodeError as e:
            print(color(f"错误: 无效的 JSON 格式的条件 - {e}", COLOR_RED))
            return 1

    rule = {
        "rule_id": args.rule_id,
        "name": args.name,
        "type": args.type,
        "enabled": True,
        "severity": args.severity or "warning",
        "condition": condition,
        "message": args.message,
    }
    if args.suggestion:
        rule["suggestion"] = args.suggestion

    try:
        loader = JsonRuleLoader()
        loader.append_rule(rule, str(rules_file))
        print(color(f"✓ 规则已添加: {args.rule_id} - {args.name}", COLOR_GREEN))
    except Exception as e:
        print(color(f"错误: 添加规则失败 - {e}", COLOR_RED))
        return 1

    return 0


# ----------------------------------------------------------------------
# 子命令：remove-rule（删除规则）
# ----------------------------------------------------------------------

def cmd_remove_rule(args: argparse.Namespace) -> int:
    """删除规则"""
    from rule_parser import JsonRuleLoader

    rules_path = Path(args.rules)
    if rules_path.is_dir():
        json_files = list(rules_path.glob("*.json"))
        if not json_files:
            print(color("错误: 规则目录中没有 JSON 文件", COLOR_RED))
            return 1
        rules_file = json_files[0]
    else:
        rules_file = rules_path

    try:
        loader = JsonRuleLoader()
        removed = loader.remove_rule(args.rule_id, str(rules_file))
        if removed:
            print(color(f"✓ 规则已删除: {args.rule_id}", COLOR_GREEN))
        else:
            print(color(f"未找到规则: {args.rule_id}", COLOR_YELLOW))
    except Exception as e:
        print(color(f"错误: 删除规则失败 - {e}", COLOR_RED))
        return 1

    return 0


# ----------------------------------------------------------------------
# 子命令：update-rule（更新规则）
# ----------------------------------------------------------------------

def cmd_update_rule(args: argparse.Namespace) -> int:
    """更新规则"""
    from rule_parser import JsonRuleLoader

    rules_path = Path(args.rules)
    if rules_path.is_dir():
        json_files = list(rules_path.glob("*.json"))
        if not json_files:
            print(color("错误: 规则目录中没有 JSON 文件", COLOR_RED))
            return 1
        rules_file = json_files[0]
    else:
        rules_file = rules_path

    condition = None
    if args.condition:
        try:
            condition = json.loads(args.condition)
        except json.JSONDecodeError as e:
            print(color(f"错误: 无效的 JSON 格式的条件 - {e}", COLOR_RED))
            return 1

    rule = {"rule_id": args.rule_id}
    if args.name:
        rule["name"] = args.name
    if args.type:
        rule["type"] = args.type
    if args.severity:
        rule["severity"] = args.severity
    if condition is not None:
        rule["condition"] = condition
    if args.message:
        rule["message"] = args.message
    if args.suggestion:
        rule["suggestion"] = args.suggestion
    if args.enabled is not None:
        rule["enabled"] = args.enabled

    try:
        loader = JsonRuleLoader()
        updated = loader.update_rule(rule, str(rules_file))
        if updated:
            print(color(f"✓ 规则已更新: {args.rule_id}", COLOR_GREEN))
        else:
            print(color(f"未找到规则: {args.rule_id}", COLOR_YELLOW))
    except Exception as e:
        print(color(f"错误: 更新规则失败 - {e}", COLOR_RED))
        return 1

    return 0


# ----------------------------------------------------------------------
# 主程序入口
# ----------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="医嘱预审拦截系统 CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python cli.py audit --rules data/rules/ --input data/sample_orders.csv
  python cli.py audit --rules data/rules/ --input data/sample_orders.csv --json
  python cli.py list-rules --rules data/rules/
  python cli.py check-order --rules data/rules/ --order-json '{"order_id":"TEST001","patient_id":"P001","drugs":[{"drug_name":"头孢"}]}'
  python cli.py add-rule --rules data/rules/ --rule-id R001 --name "测试规则" --type drug_interaction --message "测试"
  python cli.py remove-rule --rules data/rules/ --rule-id R001
  python cli.py update-rule --rules data/rules/ --rule-id R001 --message "新信息"
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # ------------------------------------------------------------------
    # audit 子命令
    # ------------------------------------------------------------------
    audit_parser = subparsers.add_parser(
        "audit",
        help="批量审核医嘱",
        description="读取医嘱数据文件（CSV/JSON），对照规则进行批量审核",
    )
    audit_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    audit_parser.add_argument(
        "--input", "-i",
        required=True,
        help="医嘱数据文件路径（CSV 或 JSON）",
    )
    audit_parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="输出 JSON 格式（便于重定向）",
    )
    audit_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细信息",
    )
    audit_parser.add_argument(
        "--export", "-e",
        help="导出报告文件路径（支持 .csv, .json, .html 格式）",
    )

    # ------------------------------------------------------------------
    # list-rules 子命令
    # ------------------------------------------------------------------
    list_parser = subparsers.add_parser(
        "list-rules",
        help="列出规则",
        description="列出所有已加载的规则",
    )
    list_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    list_parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="输出 JSON 格式",
    )
    list_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细信息（包含规则条件）",
    )

    # ------------------------------------------------------------------
    # check-order 子命令
    # ------------------------------------------------------------------
    check_parser = subparsers.add_parser(
        "check-order",
        help="审核单条医嘱",
        description="对单条医嘱进行实时审核",
    )
    check_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    check_parser.add_argument(
        "--order-json",
        help="医嘱 JSON 字符串（inline）",
    )
    check_parser.add_argument(
        "--order-id",
        help="从 --input 文件中查找指定 order_id 的医嘱",
    )
    check_parser.add_argument(
        "--input", "-i",
        help="医嘱数据文件路径（当使用 --order-id 时需要）",
    )
    check_parser.add_argument(
        "--patient-id",
        help="患者ID（覆盖医嘱数据中的值）",
    )
    check_parser.add_argument(
        "--patient-type",
        choices=["outpatient", "inpatient"],
        help="患者类型",
    )
    check_parser.add_argument(
        "--department",
        help="科室",
    )
    check_parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="输出 JSON 格式",
    )
    check_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细信息",
    )

    # ------------------------------------------------------------------
    # add-rule 子命令
    # ------------------------------------------------------------------
    add_parser = subparsers.add_parser(
        "add-rule",
        help="添加新规则",
        description="向规则文件添加新规则",
    )
    add_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    add_parser.add_argument(
        "--rule-id",
        required=True,
        help="规则ID（唯一标识）",
    )
    add_parser.add_argument(
        "--name",
        required=True,
        help="规则名称",
    )
    add_parser.add_argument(
        "--type",
        required=True,
        choices=["drug_interaction", "test_mutual_exclusion", "indication_check", "dosage_limit"],
        help="规则类型",
    )
    add_parser.add_argument(
        "--condition",
        help="规则条件（JSON 格式）",
    )
    add_parser.add_argument(
        "--message",
        required=True,
        help="违规信息",
    )
    add_parser.add_argument(
        "--severity",
        choices=["critical", "warning", "info"],
        help="严重程度",
    )
    add_parser.add_argument(
        "--suggestion",
        help="修改建议",
    )

    # ------------------------------------------------------------------
    # remove-rule 子命令
    # ------------------------------------------------------------------
    remove_parser = subparsers.add_parser(
        "remove-rule",
        help="删除规则",
        description="从规则文件中删除指定规则",
    )
    remove_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    remove_parser.add_argument(
        "--rule-id",
        required=True,
        help="要删除的规则ID",
    )

    # ------------------------------------------------------------------
    # update-rule 子命令
    # ------------------------------------------------------------------
    update_parser = subparsers.add_parser(
        "update-rule",
        help="更新规则",
        description="更新规则文件中的已有规则",
    )
    update_parser.add_argument(
        "--rules", "-r",
        required=True,
        help="规则文件路径或规则目录路径",
    )
    update_parser.add_argument(
        "--rule-id",
        required=True,
        help="要更新的规则ID",
    )
    update_parser.add_argument(
        "--name",
        help="新规则名称",
    )
    update_parser.add_argument(
        "--type",
        choices=["drug_interaction", "test_mutual_exclusion", "indication_check", "dosage_limit"],
        help="规则类型",
    )
    update_parser.add_argument(
        "--condition",
        help="规则条件（JSON 格式）",
    )
    update_parser.add_argument(
        "--severity",
        choices=["critical", "warning", "info"],
        help="严重程度",
    )
    update_parser.add_argument(
        "--message",
        help="违规信息",
    )
    update_parser.add_argument(
        "--suggestion",
        help="修改建议",
    )
    update_parser.add_argument(
        "--enabled",
        type=lambda x: x.lower() == "true",
        help="是否启用（true/false）",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "audit":
        return cmd_audit(args)
    elif args.command == "list-rules":
        return cmd_list_rules(args)
    elif args.command == "check-order":
        return cmd_check_order(args)
    elif args.command == "add-rule":
        return cmd_add_rule(args)
    elif args.command == "remove-rule":
        return cmd_remove_rule(args)
    elif args.command == "update-rule":
        return cmd_update_rule(args)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main() or 0)