"""数据验证模块 - 输入数据验证和错误处理"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from src.models import TimelineEvent, EventType


@dataclass
class ValidationError:
    """验证错误数据类"""
    error_code: str          # 错误代码
    error_type: str          # 错误类型
    message: str             # 友好错误消息
    field_name: str          # 字段名
    field_value: any         # 字段值
    row_number: Optional[int] = None  # 行号（CSV）
    source_file: Optional[str] = None  # 来源文件


@dataclass
class ValidationResult:
    """验证结果数据类"""
    is_valid: bool                    # 是否通过验证
    errors: list[ValidationError] = field(default_factory=list)  # 错误列表
    warnings: list[str] = field(default_factory=list)  # 警告列表
    validated_count: int = 0           # 已验证的记录数
    error_count: int = 0              # 错误数
    warning_count: int = 0             # 警告数

    def add_error(self, error: ValidationError):
        """添加错误"""
        self.errors.append(error)
        self.error_count += 1
        self.is_valid = False

    def add_warning(self, warning: str):
        """添加警告"""
        self.warnings.append(warning)
        self.warning_count += 1

    def get_error_summary(self) -> dict[str, int]:
        """获取错误统计摘要"""
        summary = {}
        for error in self.errors:
            key = f"{error.error_type}:{error.error_code}"
            summary[key] = summary.get(key, 0) + 1
        return summary

    def get_friendly_report(self) -> str:
        """生成友好的错误报告"""
        if self.is_valid and not self.warnings:
            return "验证通过，无错误和警告。"

        lines = []
        lines.append("=" * 50)
        lines.append("数据验证报告")
        lines.append("=" * 50)
        lines.append(f"验证记录数: {self.validated_count}")
        lines.append(f"错误数: {self.error_count}")
        lines.append(f"警告数: {self.warning_count}")
        lines.append("")

        if self.errors:
            lines.append("错误详情:")
            lines.append("-" * 50)
            for i, error in enumerate(self.errors, 1):
                location = ""
                if error.source_file:
                    location += f"文件: {error.source_file}"
                if error.row_number:
                    location += f" 行: {error.row_number}"
                if location:
                    lines.append(f"[{i}] {location}")

                lines.append(f"    类型: {error.error_type}")
                lines.append(f"    字段: {error.field_name}")
                lines.append(f"    值: {error.field_value}")
                lines.append(f"    消息: {error.message}")
                lines.append("")

        if self.warnings:
            lines.append("警告详情:")
            lines.append("-" * 50)
            for i, warning in enumerate(self.warnings, 1):
                lines.append(f"[{i}] {warning}")

        lines.append("=" * 50)
        return "\n".join(lines)


class DataValidator:
    """数据验证器类

    用于验证 TimelineEvent 数据的完整性和正确性。
    """

    def __init__(self, strict_mode: bool = False):
        """初始化验证器

        Args:
            strict_mode: 严格模式（True 时将警告视为错误）
        """
        self.strict_mode = strict_mode
        self._error_codes = {
            "EMPTY_FIELD": "必填字段为空",
            "INVALID_FORMAT": "格式无效",
            "FUTURE_TIME": "时间晚于当前时间",
            "DUPLICATE_ID": "事件ID重复",
            "INVALID_TYPE": "事件类型无效",
            "TIME_ORDER": "时间顺序异常",
            "MISSING_REQUIRED": "缺少必填数据",
            "DATA_INTEGRITY": "数据完整性问题",
        }

    def validate_event(self, event: TimelineEvent) -> ValidationResult:
        """验证单个事件

        Args:
            event: TimelineEvent 实例

        Returns:
            ValidationResult 验证结果
        """
        result = ValidationResult(is_valid=True, validated_count=1)

        # 1. 必填字段检查
        self._check_required_fields(event, result)

        # 2. 日期格式验证
        self._check_datetime(event, result)

        # 3. 事件类型验证
        self._check_event_type(event, result)

        # 4. 数据完整性检查
        self._check_data_integrity(event, result)

        return result

    def validate_events(self, events: list[TimelineEvent]) -> ValidationResult:
        """验证事件列表

        Args:
            events: TimelineEvent 列表

        Returns:
            ValidationResult 验证结果
        """
        result = ValidationResult(is_valid=True, validated_count=len(events))

        # 检查重复事件ID
        self._check_duplicate_ids(events, result)

        # 检查时间顺序
        self._check_time_order(events, result)

        # 验证每个事件
        for event in events:
            event_result = self.validate_event(event)
            if not event_result.is_valid:
                result.is_valid = False
            result.errors.extend(event_result.errors)
            result.warnings.extend(event_result.warnings)

        result.error_count = len(result.errors)
        result.warning_count = len(result.warnings)

        return result

    def _check_required_fields(self, event: TimelineEvent, result: ValidationResult):
        """检查必填字段"""
        # event_id 检查
        if not event.event_id or not str(event.event_id).strip():
            result.add_error(ValidationError(
                error_code="EMPTY_FIELD",
                error_type="必填字段为空",
                message=f"event_id 不能为空，请检查行 {event.source_line}",
                field_name="event_id",
                field_value=event.event_id,
                row_number=event.source_line,
                source_file=event.source_file
            ))

        # patient_id 检查
        if not event.patient_id or not str(event.patient_id).strip():
            result.add_error(ValidationError(
                error_code="EMPTY_FIELD",
                error_type="必填字段为空",
                message=f"patient_id 不能为空，请检查行 {event.source_line}",
                field_name="patient_id",
                field_value=event.patient_id,
                row_number=event.source_line,
                source_file=event.source_file
            ))

        # event_name 检查
        if not event.event_name or not str(event.event_name).strip():
            result.add_error(ValidationError(
                error_code="EMPTY_FIELD",
                error_type="必填字段为空",
                message=f"event_name 不能为空，请检查行 {event.source_line}",
                field_name="event_name",
                field_value=event.event_name,
                row_number=event.source_line,
                source_file=event.source_file
            ))

    def _check_datetime(self, event: TimelineEvent, result: ValidationResult):
        """检查日期时间"""
        if event.event_time is None:
            result.add_error(ValidationError(
                error_code="EMPTY_FIELD",
                error_type="必填字段为空",
                message=f"event_time 不能为空，请检查行 {event.source_line}",
                field_name="event_time",
                field_value=None,
                row_number=event.source_line,
                source_file=event.source_file
            ))
            return

        # 检查时间是否晚于当前时间
        if event.event_time > datetime.now():
            result.add_error(ValidationError(
                error_code="FUTURE_TIME",
                error_type="时间异常",
                message=f"事件时间 {event.event_time} 晚于当前时间，可能存在数据错误",
                field_name="event_time",
                field_value=event.event_time,
                row_number=event.source_line,
                source_file=event.source_file
            ))

    def _check_event_type(self, event: TimelineEvent, result: ValidationResult):
        """检查事件类型"""
        if not isinstance(event.event_type, EventType):
            result.add_error(ValidationError(
                error_code="INVALID_TYPE",
                error_type="事件类型无效",
                message=f"event_type 必须是 EventType 枚举类型，当前值: {event.event_type}",
                field_name="event_type",
                field_value=event.event_type,
                row_number=event.source_line,
                source_file=event.source_file
            ))

    def _check_data_integrity(self, event: TimelineEvent, result: ValidationResult):
        """检查数据完整性"""
        # 检查 event_id 是否为自动生成的（如果大量出现可能表示原始ID有问题）
        if event.event_id and str(event.event_id).startswith("auto_"):
            result.add_warning(
                f"事件ID为自动生成 ({event.event_id})，原始数据可能缺少有效ID标识"
            )

    def _check_duplicate_ids(self, events: list[TimelineEvent], result: ValidationResult):
        """检查重复事件ID"""
        seen_ids = {}
        for event in events:
            if event.event_id in seen_ids:
                seen_ids[event.event_id].append(event)
            else:
                seen_ids[event.event_id] = [event]

        for event_id, dup_events in seen_ids.items():
            if len(dup_events) > 1:
                locations = []
                for e in dup_events:
                    loc = f"行 {e.source_line}"
                    if e.source_file:
                        loc = f"{e.source_file} {loc}"
                    locations.append(loc)

                result.add_error(ValidationError(
                    error_code="DUPLICATE_ID",
                    error_type="重复数据",
                    message=f"发现 {len(dup_events)} 条相同 event_id ({event_id}) 的记录: {', '.join(locations)}",
                    field_name="event_id",
                    field_value=event_id,
                    source_file=", ".join(set(e.source_file for e in dup_events if e.source_file))
                ))

    def _check_time_order(self, events: list[TimelineEvent], result: ValidationResult):
        """检查时间顺序（同一患者内）"""
        # 按患者分组
        patient_events: dict[str, list[TimelineEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        # 检查每个患者的时间顺序
        for patient_id, p_events in patient_events.items():
            sorted_events = sorted(p_events, key=lambda e: e.event_time)
            for i in range(len(sorted_events) - 1):
                curr = sorted_events[i]
                next_e = sorted_events[i + 1]
                if curr.event_time > next_e.event_time:
                    result.add_warning(
                        f"患者 {patient_id}: 事件时间顺序异常 "
                        f"({curr.event_name} {curr.event_time} -> "
                        f"{next_e.event_name} {next_e.event_time})"
                    )
