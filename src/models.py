"""数据模型定义 - 时间线事件数据模型"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Any


class EventType(Enum):
    """事件类型枚举"""
    ORDER = "ORDER"       # 医嘱
    BILL = "BILL"         # 计费
    NURSING = "NURSING"   # 护理记录


class Severity(Enum):
    """断点严重程度枚举"""
    HIGH = "HIGH"     # 高危
    MEDIUM = "MEDIUM" # 中危
    LOW = "LOW"       # 低危


@dataclass
class TimelineEvent:
    """时间线事件数据类

    Attributes:
        event_id: 事件唯一标识
        patient_id: 患者ID
        event_type: 事件类型（ORDER/BILL/NURSING）
        event_time: 事件发生时间
        event_name: 事件名称（如医嘱项目名称）
        event_data: 事件附加数据（如医嘱内容、计费金额等）
        source_file: 来源文件
        source_line: 来源文件行号
    """
    event_id: str
    patient_id: str
    event_type: EventType
    event_time: datetime
    event_name: str
    event_data: dict[str, Any] = field(default_factory=dict)
    source_file: Optional[str] = None
    source_line: Optional[int] = None

    def __post_init__(self):
        """数据类型校验"""
        if not self.event_id:
            raise ValueError("event_id 不能为空")
        if not self.patient_id:
            raise ValueError("patient_id 不能为空")
        if not isinstance(self.event_type, EventType):
            raise ValueError(f"event_type 必须是 EventType 枚举类型，当前值: {self.event_type}")

    def __lt__(self, other: "TimelineEvent") -> bool:
        """按时间排序比较"""
        if not isinstance(other, TimelineEvent):
            return NotImplemented
        return self.event_time < other.event_time

    def __le__(self, other: "TimelineEvent") -> bool:
        """按时间排序比较（小于等于）"""
        if not isinstance(other, TimelineEvent):
            return NotImplemented
        return self.event_time <= other.event_time

    def __gt__(self, other: "TimelineEvent") -> bool:
        """按时间排序比较（大于）"""
        if not isinstance(other, TimelineEvent):
            return NotImplemented
        return self.event_time > other.event_time

    def __ge__(self, other: "TimelineEvent") -> bool:
        """按时间排序比较（大于等于）"""
        if not isinstance(other, TimelineEvent):
            return NotImplemented
        return self.event_time >= other.event_time

    def time_diff_seconds(self, other: "TimelineEvent") -> float:
        """计算与另一个事件的时间差（秒）"""
        if not isinstance(other, TimelineEvent):
            raise TypeError(f"other 必须是 TimelineEvent 类型，当前类型: {type(other)}")
        delta = self.event_time - other.event_time
        return abs(delta.total_seconds())

    def validate(self) -> list[str]:
        """验证事件数据，返回错误列表（空列表表示验证通过）"""
        errors = []

        if not self.event_id or not self.event_id.strip():
            errors.append("event_id 不能为空")

        if not self.patient_id or not self.patient_id.strip():
            errors.append("patient_id 不能为空")

        if self.event_time > datetime.now():
            errors.append(f"事件时间 {self.event_time} 晚于当前时间，可能存在数据错误")

        if not self.event_name or not self.event_name.strip():
            errors.append("event_name 不能为空")

        return errors

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "event_id": self.event_id,
            "patient_id": self.patient_id,
            "event_type": self.event_type.value,
            "event_time": self.event_time.isoformat(),
            "event_name": self.event_name,
            "event_data": self.event_data,
            "source_file": self.source_file,
            "source_line": self.source_line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimelineEvent":
        """从字典创建实例"""
        event_type = EventType(data["event_type"]) if isinstance(data["event_type"], str) else data["event_type"]

        event_time = data["event_time"]
        if isinstance(event_time, str):
            # 尝试多种日期格式
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d"]:
                try:
                    event_time = datetime.strptime(event_time, fmt)
                    break
                except ValueError:
                    continue

        return cls(
            event_id=data["event_id"],
            patient_id=data["patient_id"],
            event_type=event_type,
            event_time=event_time,
            event_name=data["event_name"],
            event_data=data.get("event_data", {}),
            source_file=data.get("source_file"),
            source_line=data.get("source_line"),
        )


@dataclass
class Breakpoint:
    """可疑断点数据类

    Attributes:
        breakpoint_id: 断点唯一标识
        patient_id: 患者ID
        severity: 严重程度
        breakpoint_type: 断点类型
        description: 断点描述
        related_events: 关联的事件列表
        suggestion: 整改建议
        detected_at: 检测时间
    """
    breakpoint_id: str
    patient_id: str
    severity: Severity
    breakpoint_type: str
    description: str
    related_events: list[TimelineEvent] = field(default_factory=list)
    suggestion: str = ""
    detected_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        """数据类型校验"""
        if not self.breakpoint_id:
            raise ValueError("breakpoint_id 不能为空")
        if not self.patient_id:
            raise ValueError("patient_id 不能为空")
        if not isinstance(self.severity, Severity):
            raise ValueError(f"severity 必须是 Severity 枚举类型")

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "breakpoint_id": self.breakpoint_id,
            "patient_id": self.patient_id,
            "severity": self.severity.value,
            "breakpoint_type": self.breakpoint_type,
            "description": self.description,
            "related_events": [e.to_dict() for e in self.related_events] if self.related_events else [],
            "suggestion": self.suggestion,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
        }


@dataclass
class TimelineStats:
    """时间线统计数据类"""
    total_events: int = 0
    order_count: int = 0
    bill_count: int = 0
    nursing_count: int = 0
    patient_count: int = 0
    breakpoint_count: int = 0
    high_severity_count: int = 0
    medium_severity_count: int = 0
    low_severity_count: int = 0
    time_range_start: Optional[datetime] = None
    time_range_end: Optional[datetime] = None

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "total_events": self.total_events,
            "order_count": self.order_count,
            "bill_count": self.bill_count,
            "nursing_count": self.nursing_count,
            "patient_count": self.patient_count,
            "breakpoint_count": self.breakpoint_count,
            "high_severity_count": self.high_severity_count,
            "medium_severity_count": self.medium_severity_count,
            "low_severity_count": self.low_severity_count,
            "time_range_start": self.time_range_start.isoformat() if self.time_range_start else None,
            "time_range_end": self.time_range_end.isoformat() if self.time_range_end else None,
        }
