#!/usr/bin/env python3
"""
医嘱测试数据生成器
生成模拟医嘱数据（正常医嘱 + 故意植入违规的医嘱），用于测试审核引擎
"""

import argparse
import csv
import random
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any


# 科室列表
DEPARTMENTS = [
    "内分泌科", "呼吸内科", "消化内科", "心内科", "神经内科",
    "普外科", "骨科", "ICU", "急诊科", "康复科", "肿瘤科", "儿科"
]

# 医生列表
DOCTORS = ["张医生", "李医生", "王医生", "赵医生", "孙医生", "周医生", "吴医生", "郑医生"]

# 诊断列表（按科室分组）
DIAGNOSIS_BY_DEPT = {
    "内分泌科": ["2型糖尿病", "甲状腺功能亢进", "糖尿病肾病", "骨质疏松"],
    "呼吸内科": ["肺炎", "支气管炎", "慢性阻塞性肺疾病", "哮喘"],
    "消化内科": ["急性胃炎", "胃溃疡", "十二指肠溃疡", "脂肪肝"],
    "心内科": ["高血压", "冠心病", "心绞痛", "心律失常"],
    "神经内科": ["脑梗死", "头痛", "眩晕", "帕金森病"],
    "普外科": ["胆囊炎", "阑尾炎", "腹股沟疝", "甲状腺结节"],
    "骨科": ["骨折", "腰椎间盘突出", "关节炎", "骨质增生"],
    "ICU": ["多器官功能障碍", "脓毒症", "呼吸衰竭", "休克"],
    "急诊科": ["上呼吸道感染", "急性胃肠炎", "胸痛", "头晕"],
    "康复科": ["脑梗死后遗症", "骨折后康复", "脊髓损伤", "脑外伤康复"],
    "肿瘤科": ["肺癌", "胃癌", "乳腺癌", "结直肠癌"],
    "儿科": ["支气管肺炎", "腹泻", "手足口病", "过敏性紫癜"]
}

# 正常药品组合（按科室）
NORMAL_DRUGS = {
    "内分泌科": ["二甲双胍", "格列美脲", "胰岛素", "阿卡波糖", "吡格列酮"],
    "呼吸内科": ["头孢曲松", "阿奇霉素", "左氧氟沙星", "氨溴索", "布地奈德"],
    "消化内科": ["奥美拉唑", "铝碳酸镁", "多潘立酮", "蒙脱石散"],
    "心内科": ["硝苯地平", "美托洛尔", "阿司匹林", "他汀类", "硝酸甘油"],
    "神经内科": ["银杏叶提取物", "胞磷胆碱", "奥拉西坦", "氟桂利嗪"],
    "普外科": ["头孢唑林", "奥硝唑", "泮托拉唑", "脂肪乳", "氨基酸"],
    "骨科": ["布洛芬", "氨基葡萄糖", "钙尔奇", "骨肽", "氯唑沙宗"],
    "ICU": ["胸腺肽", "人血白蛋白", "多巴胺", "去甲肾上腺素", "呋塞米"],
    "急诊科": ["左氧氟沙星", "甲硝唑", "奥司他韦", "柴胡", "补液盐"],
    "康复科": ["物理治疗", "作业治疗", "言语治疗", "针灸", "推拿"],
    "肿瘤科": ["化疗药物", "止吐药", "营养支持", "免疫增强剂"],
    "儿科": ["布洛芬混悬液", "蒙脱石散", "益生菌", "氨溴索口服液"]
}

# 正常检验项目
NORMAL_LAB_ITEMS = [
    ["血常规"], ["尿常规"], ["大便常规"], ["肝功能组合", "ALT", "AST"],
    ["肾功能组合", "肌酐", "尿素氮"], ["血糖"], ["血脂组合"],
    ["凝血功能"], ["电解质"], ["心肌酶谱"], ["糖化血红蛋白"],
    ["甲状腺功能组合"], ["肿瘤标志物组合"], ["传染病筛查"]
]

# 正常检查项目
NORMAL_EXAM_ITEMS = [
    ["心电图"], ["胸部X片"], ["腹部B超"], ["心脏彩超"], ["头颅CT"],
    ["腹部CT"], ["磁共振成像"], ["胃镜"], ["肠镜"], ["支气管镜"]
]

# 违规药品组合 - 抗生素联用
VIOLATION_DRUG_INTERACTIONS = [
    (["头孢", "甲硝唑"], "抗生素联用风险：头孢类+甲硝唑可能增加不良反应"),
    (["左氧氟沙星", "氨茶碱"], "左氧氟沙星+氨茶碱：喹诺酮类降低氨茶碱代谢"),
    (["阿奇霉素", "阿莫西林"], "抗生素联用：无明确指征联合使用"),
    (["头孢曲松", "头孢克肟"], "头孢类抗生素联合：同类药物联用无相加作用"),
    (["庆大霉素", "呋塞米"], "氨基糖苷类+袢利尿剂：耳肾毒性增强"),
    (["红霉素", "辛伐他汀"], "大环内酯类+他汀：横纹肌溶解风险")
]

# 违规检验互斥组合
VIOLATION_TEST_MUTUAL = [
    (["血糖", "糖化血红蛋白"], "血糖与糖化血红蛋白同时检测：指标重复"),
    (["空腹血糖", "餐后2小时血糖"], "空腹血糖与餐后血糖同时检测：择一即可"),
    (["ALT", "AST", "肝功能组合"], "肝功能组合已包含ALT/AST，单独开具有重复")
]

# 违规剂量（药品：[超标剂量列表]）
VIOLATION_DOSAGE = [
    ("头孢曲松", ">4g/日", "日剂量超标"),
    ("左氧氟沙星", ">0.5g/日", "日剂量超标"),
    ("阿奇霉素", ">0.5g/日", "日剂量超标"),
    ("氨溴索", ">120mg/日", "日剂量超标")
]

# 处方类型
ORDER_TYPES = ["outpatient", "inpatient"]


def random_date(days_back: int = 30) -> str:
    """生成随机日期（过去N天内）"""
    delta = random.randint(0, days_back)
    date = datetime.now() - timedelta(days=delta)
    return date.strftime("%Y-%m-%d")


def generate_patient_id(index: int) -> str:
    """生成患者ID"""
    return f"P{index:04d}"


def generate_order_id(index: int) -> str:
    """生成医嘱ID"""
    return f"ORD{datetime.now().strftime('%Y%m%d')}{index:03d}"


def generate_normal_order(order_id: str, patient_id: str, order_index: int) -> Dict[str, Any]:
    """生成正常医嘱"""
    dept = random.choice(DEPARTMENTS)
    diagnosis = random.choice(DIAGNOSIS_BY_DEPT.get(dept, ["一般疾病"]))

    # 决定是药品还是检验/检查
    item_type = random.choice(["drug", "lab", "exam", "drug"])

    if item_type == "drug":
        drugs = random.sample(NORMAL_DRUGS.get(dept, ["一般药品"]), min(random.randint(1, 3), len(NORMAL_DRUGS.get(dept, ["一般药品"]))))
        drugs_or_items = json.dumps(drugs, ensure_ascii=False)
        order_type = random.choice(ORDER_TYPES)
    elif item_type == "lab":
        lab = random.choice(NORMAL_LAB_ITEMS)
        drugs_or_items = json.dumps(lab, ensure_ascii=False)
        order_type = random.choice(ORDER_TYPES)
    else:
        exam = random.choice(NORMAL_EXAM_ITEMS)
        drugs_or_items = json.dumps(exam, ensure_ascii=False)
        order_type = random.choice(ORDER_TYPES)

    return {
        "order_id": order_id,
        "patient_id": patient_id,
        "order_type": order_type,
        "order_date": random_date(),
        "department": dept,
        "doctor": random.choice(DOCTORS),
        "drugs_or_items": drugs_or_items,
        "diagnosis": diagnosis,
        "amount": random.randint(1, 10),
        "unit": random.choice(["盒", "支", "瓶", "片", "项", "次"])
    }


def generate_violation_order(order_id: str, patient_id: str, order_index: int, violation_type: str) -> Dict[str, Any]:
    """生成违规医嘱"""
    dept = random.choice(DEPARTMENTS)
    diagnosis = random.choice(DIAGNOSIS_BY_DEPT.get(dept, ["一般疾病"]))

    if violation_type == "drug_interaction":
        # 选择一个违规药品组合
        drugs, msg = random.choice(VIOLATION_DRUG_INTERACTIONS)
        drugs_or_items = json.dumps(drugs, ensure_ascii=False)
        diagnosis = "感染性疾病"  # 确保诊断与用药逻辑一致
    elif violation_type == "test_mutual":
        # 选择一个违规检验组合
        tests, msg = random.choice(VIOLATION_TEST_MUTUAL)
        drugs_or_items = json.dumps(tests, ensure_ascii=False)
        diagnosis = "常规体检"  # 体检场景
    elif violation_type == "dosage":
        # 选择违规剂量药品
        drug, dosage_desc, msg = random.choice(VIOLATION_DOSAGE)
        drugs_or_items = json.dumps([drug], ensure_ascii=False)
        diagnosis = "感染性疾病"
    else:
        # 默认生成正常医嘱
        return generate_normal_order(order_id, patient_id, order_index)

    return {
        "order_id": order_id,
        "patient_id": patient_id,
        "order_type": random.choice(ORDER_TYPES),
        "order_date": random_date(),
        "department": dept,
        "doctor": random.choice(DOCTORS),
        "drugs_or_items": drugs_or_items,
        "diagnosis": diagnosis,
        "amount": random.randint(1, 10),
        "unit": random.choice(["盒", "支", "瓶", "片", "项", "次"])
    }


def write_csv(orders: List[Dict[str, Any]], output_file: str):
    """写入CSV文件"""
    if not orders:
        return

    fieldnames = ["order_id", "patient_id", "order_type", "order_date", "department",
                 "doctor", "drugs_or_items", "diagnosis", "amount", "unit"]

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(orders)

    print(f"已生成 {len(orders)} 条医嘱数据到 {output_file}")


def main():
    parser = argparse.ArgumentParser(description="医嘱测试数据生成器")
    parser.add_argument("--count", type=int, default=100, help="生成医嘱总数（默认100）")
    parser.add_argument("--violation-rate", type=float, default=0.3,
                       help="违规医嘱比例（默认0.3，即30%%）")
    parser.add_argument("--output", type=str, default="data/sample_orders_with_violations.csv",
                       help="输出文件路径")

    args = parser.parse_args()

    total_count = args.count
    violation_count = int(total_count * args.violation_rate)
    normal_count = total_count - violation_count

    orders = []

    # 生成正常医嘱
    for i in range(normal_count):
        order_id = generate_order_id(i + 1)
        patient_id = generate_patient_id(random.randint(1, 500))
        order = generate_normal_order(order_id, patient_id, i)
        orders.append(order)

    # 生成违规医嘱（按类型均匀分布）
    violation_types = ["drug_interaction", "test_mutual", "dosage"]
    per_type_count = violation_count // len(violation_types)

    order_index = normal_count
    for vtype in violation_types:
        for j in range(per_type_count):
            order_index += 1
            order_id = generate_order_id(order_index)
            patient_id = generate_patient_id(random.randint(1, 500))
            order = generate_violation_order(order_id, patient_id, order_index, vtype)
            orders.append(order)

    # 如果还有剩余配额，补充分配到 drug_interaction
    remaining = violation_count - per_type_count * len(violation_types)
    for j in range(remaining):
        order_index += 1
        order_id = generate_order_id(order_index)
        patient_id = generate_patient_id(random.randint(1, 500))
        order = generate_violation_order(order_id, patient_id, order_index, "drug_interaction")
        orders.append(order)

    # 随机打乱顺序
    random.shuffle(orders)

    # 重新编号
    for i, order in enumerate(orders):
        order["order_id"] = generate_order_id(i + 1)

    # 写入文件
    output_path = f"order-preaudit/{args.output}" if not args.output.startswith("order-preaudit/") else args.output
    write_csv(orders, output_path)

    # 打印统计
    print(f"\n=== 数据统计 ===")
    print(f"总医嘱数: {len(orders)}")
    print(f"正常医嘱: {normal_count}")
    print(f"违规医嘱: {violation_count}")
    print(f"  - 抗生素联用: {per_type_count + remaining}")
    print(f"  - 检验互斥: {per_type_count}")
    print(f"  - 剂量超标: {per_type_count}")


if __name__ == "__main__":
    main()
