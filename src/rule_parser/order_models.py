"""医嘱数据模型"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum
import csv
import json
from pathlib import Path


class OrderType(Enum):
    """医嘱类型枚举"""
    OUTPATIENT_PRESCRIPTION = "outpatient_prescription"  # 门诊处方
    INPATIENT_ORDER = "inpatient_order"                  # 住院医嘱
    LAB_ORDER = "lab_order"                              # 检验医嘱
    EXAM_ORDER = "exam_order"                            # 检查医嘱
    UNKNOWN = "unknown"


class OrderStatus(Enum):
    """医嘱状态"""
    PENDING = "pending"     # 待执行
    EXECUTED = "executed"   # 已执行
    CANCELLED = "cancelled" # 已取消
    COMPLETED = "completed" # 已完成


@dataclass
class DrugItem:
    """药品项目"""
    drug_code: str           # 药品编码
    drug_name: str           # 药品名称
    specification: str       # 规格
    unit: str                # 单位
    quantity: float          # 数量
    dosage: float            # 单次剂量
    dosage_unit: str         # 剂量单位
    route: str               # 用药途径（口服/静注/肌注等）
    frequency: str           # 频次
    duration: str            # 疗程
    price: float = 0.0       # 单价

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drug_code": self.drug_code,
            "drug_name": self.drug_name,
            "specification": self.specification,
            "unit": self.unit,
            "quantity": self.quantity,
            "dosage": self.dosage,
            "dosage_unit": self.dosage_unit,
            "route": self.route,
            "frequency": self.frequency,
            "duration": self.duration,
            "price": self.price
        }


@dataclass
class LabItem:
    """检验项目"""
    test_code: str           # 检验项目编码
    test_name: str            # 检验项目名称
    specimen_type: str        # 标本类型
    volume: float = 0.0       # 标本量
    unit: str = ""            # 单位

    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_code": self.test_code,
            "test_name": self.test_name,
            "specimen_type": self.specimen_type,
            "volume": self.volume,
            "unit": self.unit
        }


@dataclass
class ExamItem:
    """检查项目"""
    exam_code: str            # 检查项目编码
    exam_name: str            # 检查项目名称
    body_part: str            # 检查部位
    method: str = ""          # 检查方法

    def to_dict(self) -> Dict[str, Any]:
        return {
            "exam_code": self.exam_code,
            "exam_name": self.exam_name,
            "body_part": self.body_part,
            "method": self.method
        }


@dataclass
class BaseOrder:
    """医嘱基类"""
    order_id: str
    patient_id: str
    patient_type: str        # outpatient, inpatient
    department: str           # 开立科室
    doctor_id: str            # 开立医生
    doctor_name: str          # 医生姓名
    order_time: str          # 开立时间
    visit_date: str          # 就诊日期
    status: OrderStatus = OrderStatus.PENDING
    order_type: OrderType = OrderType.UNKNOWN
    items: List[Any] = field(default_factory=list)
    total_amount: float = 0.0  # 总金额
    diagnosis: str = ""      # 诊断
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "patient_type": self.patient_type,
            "department": self.department,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor_name,
            "order_time": self.order_time,
            "visit_date": self.visit_date,
            "status": self.status.value,
            "order_type": self.order_type.value,
            "items": [self._item_to_dict(item) for item in self.items],
            "total_amount": self.total_amount,
            "diagnosis": self.diagnosis,
            "metadata": self.metadata
        }

    def _item_to_dict(self, item: Any) -> Dict[str, Any]:
        """将医嘱项目转为字典"""
        if hasattr(item, 'to_dict'):
            return item.to_dict()
        return item

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BaseOrder":
        """从字典创建BaseOrder对象"""
        try:
            order_type = OrderType(data.get("order_type", "unknown"))
        except ValueError:
            order_type = OrderType.UNKNOWN

        try:
            status = OrderStatus(data.get("status", "pending"))
        except ValueError:
            status = OrderStatus.PENDING

        return cls(
            order_id=data.get("order_id", ""),
            patient_id=data.get("patient_id", ""),
            patient_type=data.get("patient_type", ""),
            department=data.get("department", ""),
            doctor_id=data.get("doctor_id", ""),
            doctor_name=data.get("doctor_name", ""),
            order_time=data.get("order_time", ""),
            visit_date=data.get("visit_date", ""),
            status=status,
            order_type=order_type,
            items=data.get("items", []),
            total_amount=data.get("total_amount", 0.0),
            diagnosis=data.get("diagnosis", ""),
            metadata=data.get("metadata", {})
        )


@dataclass
class OutpatientPrescription(BaseOrder):
    """门诊处方"""
    prescription_type: str = ""   # 处方类型（普通/精神/麻醉等）
    diagnosis: str = ""           # 诊断
    age: int = 0                 # 年龄
    gender: str = ""             # 性别

    def __post_init__(self):
        self.order_type = OrderType.OUTPATIENT_PRESCRIPTION
        if not self.items:
            self.items = []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OutpatientPrescription":
        """从字典创建门诊处方"""
        order = super().from_dict(data)
        prescription = cls(
            order_id=order.order_id,
            patient_id=order.patient_id,
            patient_type=order.patient_type,
            department=order.department,
            doctor_id=order.doctor_id,
            doctor_name=order.doctor_name,
            order_time=order.order_time,
            visit_date=order.visit_date,
            status=order.status,
            order_type=OrderType.OUTPATIENT_PRESCRIPTION,
            items=order.items,
            total_amount=order.total_amount,
            diagnosis=data.get("diagnosis", ""),
            prescription_type=data.get("prescription_type", ""),
            age=data.get("age", 0),
            gender=data.get("gender", "")
        )
        prescription.metadata = data.get("metadata", {})
        return prescription


@dataclass
class InpatientOrder(BaseOrder):
    """住院医嘱"""
    admission_date: str = ""     # 入院日期
    bed_no: str = ""             # 床位号
    diagnosis: str = ""          # 诊断
    order_category: str = ""     # 医嘱类别（长期/临时）

    def __post_init__(self):
        self.order_type = OrderType.INPATIENT_ORDER
        if not self.items:
            self.items = []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InpatientOrder":
        """从字典创建住院医嘱"""
        order = super().from_dict(data)
        inpatient = cls(
            order_id=order.order_id,
            patient_id=order.patient_id,
            patient_type=order.patient_type,
            department=order.department,
            doctor_id=order.doctor_id,
            doctor_name=order.doctor_name,
            order_time=order.order_time,
            visit_date=order.visit_date,
            status=order.status,
            order_type=OrderType.INPATIENT_ORDER,
            items=order.items,
            total_amount=order.total_amount,
            diagnosis=data.get("diagnosis", ""),
            admission_date=data.get("admission_date", ""),
            bed_no=data.get("bed_no", ""),
            order_category=data.get("order_category", "")
        )
        inpatient.metadata = data.get("metadata", {})
        return inpatient


@dataclass
class LabOrder(BaseOrder):
    """检验医嘱"""
    specimen_type: str = ""      # 标本类型
    specimen_collection_time: str = ""  # 标本采集时间
    urgency_level: str = ""      # 紧急程度（常规/紧急/加急）

    def __post_init__(self):
        self.order_type = OrderType.LAB_ORDER
        if not self.items:
            self.items = []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LabOrder":
        """从字典创建检验医嘱"""
        order = super().from_dict(data)
        lab = cls(
            order_id=order.order_id,
            patient_id=order.patient_id,
            patient_type=order.patient_type,
            department=order.department,
            doctor_id=order.doctor_id,
            doctor_name=order.doctor_name,
            order_time=order.order_time,
            visit_date=order.visit_date,
            status=order.status,
            order_type=OrderType.LAB_ORDER,
            items=order.items,
            total_amount=order.total_amount,
            diagnosis=data.get("diagnosis", ""),
            specimen_type=data.get("specimen_type", ""),
            specimen_collection_time=data.get("specimen_collection_time", ""),
            urgency_level=data.get("urgency_level", "")
        )
        lab.metadata = data.get("metadata", {})
        return lab


@dataclass
class ExamOrder(BaseOrder):
    """检查医嘱"""
    exam_part: str = ""          # 检查部位
    exam_method: str = ""         # 检查方法
    appointment_time: str = ""    # 预约时间
    urgency_level: str = ""      # 紧急程度

    def __post_init__(self):
        self.order_type = OrderType.EXAM_ORDER
        if not self.items:
            self.items = []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExamOrder":
        """从字典创建检查医嘱"""
        order = super().from_dict(data)
        exam = cls(
            order_id=order.order_id,
            patient_id=order.patient_id,
            patient_type=order.patient_type,
            department=order.department,
            doctor_id=order.doctor_id,
            doctor_name=order.doctor_name,
            order_time=order.order_time,
            visit_date=order.visit_date,
            status=order.status,
            order_type=OrderType.EXAM_ORDER,
            items=order.items,
            total_amount=order.total_amount,
            diagnosis=data.get("diagnosis", ""),
            exam_part=data.get("exam_part", ""),
            exam_method=data.get("exam_method", ""),
            appointment_time=data.get("appointment_time", ""),
            urgency_level=data.get("urgency_level", "")
        )
        exam.metadata = data.get("metadata", {})
        return exam


def from_json(filepath: str) -> List[BaseOrder]:
    """从JSON文件读取医嘱数据"""
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)

    orders = []
    if isinstance(data, list):
        order_list = data
    elif isinstance(data, dict) and "orders" in data:
        order_list = data["orders"]
    else:
        order_list = [data]

    for item in order_list:
        order_type_str = item.get("order_type", "unknown")
        try:
            order_type = OrderType(order_type_str)
        except ValueError:
            order_type = OrderType.UNKNOWN

        if order_type == OrderType.OUTPATIENT_PRESCRIPTION:
            orders.append(OutpatientPrescription.from_dict(item))
        elif order_type == OrderType.INPATIENT_ORDER:
            orders.append(InpatientOrder.from_dict(item))
        elif order_type == OrderType.LAB_ORDER:
            orders.append(LabOrder.from_dict(item))
        elif order_type == OrderType.EXAM_ORDER:
            orders.append(ExamOrder.from_dict(item))
        else:
            # 尝试根据数据结构推断类型
            if "prescription_type" in item:
                orders.append(OutpatientPrescription.from_dict(item))
            elif "admission_date" in item or "bed_no" in item:
                orders.append(InpatientOrder.from_dict(item))
            elif "specimen_type" in item:
                orders.append(LabOrder.from_dict(item))
            elif "exam_part" in item:
                orders.append(ExamOrder.from_dict(item))
            else:
                orders.append(BaseOrder.from_dict(item))

    return orders


def from_csv(filepath: str) -> List[BaseOrder]:
    """从CSV文件批量读取医嘱数据"""
    orders = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # 根据是否有特定字段推断医嘱类型
            if "prescription_type" in row or "处方类型" in row:
                order = OutpatientPrescription(
                    order_id=row.get("order_id", row.get("医嘱ID", "")),
                    patient_id=row.get("patient_id", row.get("患者ID", "")),
                    patient_type=row.get("patient_type", row.get("患者类型", "outpatient")),
                    department=row.get("department", row.get("科室", "")),
                    doctor_id=row.get("doctor_id", row.get("医生ID", "")),
                    doctor_name=row.get("doctor_name", row.get("医生姓名", "")),
                    order_time=row.get("order_time", row.get("开立时间", "")),
                    visit_date=row.get("visit_date", row.get("就诊日期", "")),
                    prescription_type=row.get("prescription_type", row.get("处方类型", "")),
                    diagnosis=row.get("diagnosis", row.get("诊断", "")),
                    age=int(row.get("age", row.get("年龄", 0)) or 0),
                    gender=row.get("gender", row.get("性别", "")),
                    total_amount=float(row.get("total_amount", row.get("总金额", 0)) or 0)
                )
            elif "admission_date" in row or "bed_no" in row or "入院日期" in row:
                order = InpatientOrder(
                    order_id=row.get("order_id", row.get("医嘱ID", "")),
                    patient_id=row.get("patient_id", row.get("患者ID", "")),
                    patient_type=row.get("patient_type", row.get("患者类型", "inpatient")),
                    department=row.get("department", row.get("科室", "")),
                    doctor_id=row.get("doctor_id", row.get("医生ID", "")),
                    doctor_name=row.get("doctor_name", row.get("医生姓名", "")),
                    order_time=row.get("order_time", row.get("开立时间", "")),
                    visit_date=row.get("visit_date", row.get("就诊日期", "")),
                    admission_date=row.get("admission_date", row.get("入院日期", "")),
                    bed_no=row.get("bed_no", row.get("床位号", "")),
                    diagnosis=row.get("diagnosis", row.get("诊断", "")),
                    order_category=row.get("order_category", row.get("医嘱类别", ""))
                )
            elif "specimen_type" in row or "标本类型" in row:
                order = LabOrder(
                    order_id=row.get("order_id", row.get("医嘱ID", "")),
                    patient_id=row.get("patient_id", row.get("患者ID", "")),
                    patient_type=row.get("patient_type", row.get("患者类型", "outpatient")),
                    department=row.get("department", row.get("科室", "")),
                    doctor_id=row.get("doctor_id", row.get("医生ID", "")),
                    doctor_name=row.get("doctor_name", row.get("医生姓名", "")),
                    order_time=row.get("order_time", row.get("开立时间", "")),
                    visit_date=row.get("visit_date", row.get("就诊日期", "")),
                    specimen_type=row.get("specimen_type", row.get("标本类型", "")),
                    urgency_level=row.get("urgency_level", row.get("紧急程度", ""))
                )
            elif "exam_part" in row or "检查部位" in row:
                order = ExamOrder(
                    order_id=row.get("order_id", row.get("医嘱ID", "")),
                    patient_id=row.get("patient_id", row.get("患者ID", "")),
                    patient_type=row.get("patient_type", row.get("患者类型", "outpatient")),
                    department=row.get("department", row.get("科室", "")),
                    doctor_id=row.get("doctor_id", row.get("医生ID", "")),
                    doctor_name=row.get("doctor_name", row.get("医生姓名", "")),
                    order_time=row.get("order_time", row.get("开立时间", "")),
                    visit_date=row.get("visit_date", row.get("就诊日期", "")),
                    exam_part=row.get("exam_part", row.get("检查部位", "")),
                    exam_method=row.get("exam_method", row.get("检查方法", "")),
                    urgency_level=row.get("urgency_level", row.get("紧急程度", ""))
                )
            else:
                # 默认作为 BaseOrder 处理
                order = BaseOrder(
                    order_id=row.get("order_id", row.get("医嘱ID", "")),
                    patient_id=row.get("patient_id", row.get("患者ID", "")),
                    patient_type=row.get("patient_type", row.get("患者类型", "")),
                    department=row.get("department", row.get("科室", "")),
                    doctor_id=row.get("doctor_id", row.get("医生ID", "")),
                    doctor_name=row.get("doctor_name", row.get("医生姓名", "")),
                    order_time=row.get("order_time", row.get("开立时间", "")),
                    visit_date=row.get("visit_date", row.get("就诊日期", "")),
                    total_amount=float(row.get("total_amount", row.get("总金额", 0)) or 0),
                    diagnosis=row.get("diagnosis", row.get("诊断", ""))
                )

            orders.append(order)

    return orders


def to_json(orders: List[BaseOrder], filepath: str) -> None:
    """将医嘱数据保存为JSON文件"""
    data = {
        "orders": [order.to_dict() for order in orders]
    }
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def to_csv(orders: List[BaseOrder], filepath: str) -> None:
    """将医嘱数据保存为CSV文件（扁平化）"""
    if not orders:
        return

    # 获取所有可能的字段
    fieldnames = [
        "order_id", "patient_id", "patient_type", "department", "doctor_id",
        "doctor_name", "order_time", "visit_date", "status", "order_type",
        "total_amount", "diagnosis"
    ]

    # 根据医嘱类型添加特定字段
    for order in orders:
        if isinstance(order, OutpatientPrescription):
            fieldnames.extend(["prescription_type", "age", "gender"])
        elif isinstance(order, InpatientOrder):
            fieldnames.extend(["admission_date", "bed_no", "order_category"])
        elif isinstance(order, LabOrder):
            fieldnames.extend(["specimen_type", "specimen_collection_time", "urgency_level"])
        elif isinstance(order, ExamOrder):
            fieldnames.extend(["exam_part", "exam_method", "appointment_time", "urgency_level"])

    fieldnames = list(dict.fromkeys(fieldnames))  # 去重保持顺序

    with open(filepath, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for order in orders:
            row = {
                "order_id": order.order_id,
                "patient_id": order.patient_id,
                "patient_type": order.patient_type,
                "department": order.department,
                "doctor_id": order.doctor_id,
                "doctor_name": order.doctor_name,
                "order_time": order.order_time,
                "visit_date": order.visit_date,
                "status": order.status.value,
                "order_type": order.order_type.value,
                "total_amount": order.total_amount,
                "diagnosis": order.diagnosis
            }

            if isinstance(order, OutpatientPrescription):
                row.update({
                    "prescription_type": order.prescription_type,
                    "age": order.age,
                    "gender": order.gender
                })
            elif isinstance(order, InpatientOrder):
                row.update({
                    "admission_date": order.admission_date,
                    "bed_no": order.bed_no,
                    "order_category": order.order_category
                })
            elif isinstance(order, LabOrder):
                row.update({
                    "specimen_type": order.specimen_type,
                    "specimen_collection_time": order.specimen_collection_time,
                    "urgency_level": order.urgency_level
                })
            elif isinstance(order, ExamOrder):
                row.update({
                    "exam_part": order.exam_part,
                    "exam_method": order.exam_method,
                    "appointment_time": order.appointment_time,
                    "urgency_level": order.urgency_level
                })

            writer.writerow(row)