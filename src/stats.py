"""统计摘要模块 - 数据统计摘要功能"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any

from src.models import TimelineEvent, Breakpoint, EventType, Severity, TimelineStats
from src.aligner import AlignedPatientTimeline


@dataclass
class EventCountStats:
    """事件数量统计"""
    total_events: int = 0
    order_count: int = 0
    bill_count: int = 0
    nursing_count: int = 0
    patient_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_events": self.total_events,
            "order_count": self.order_count,
            "bill_count": self.bill_count,
            "nursing_count": self.nursing_count,
            "patient_count": self.patient_count,
        }


@dataclass
class TimeRangeStats:
    """时间覆盖范围统计"""
    earliest_event_time: Optional[datetime] = None
    latest_event_time: Optional[datetime] = None
    duration_hours: float = 0.0
    duration_days: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "earliest_event_time": self.earliest_event_time.isoformat() if self.earliest_event_time else None,
            "latest_event_time": self.latest_event_time.isoformat() if self.latest_event_time else None,
            "duration_hours": round(self.duration_hours, 2),
            "duration_days": round(self.duration_days, 2),
        }


@dataclass
class BreakpointDistributionStats:
    """断点分布统计"""
    total_breakpoints: int = 0
    high_severity_count: int = 0
    medium_severity_count: int = 0
    low_severity_count: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    by_patient: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_breakpoints": self.total_breakpoints,
            "high_severity_count": self.high_severity_count,
            "medium_severity_count": self.medium_severity_count,
            "low_severity_count": self.low_severity_count,
            "by_type": self.by_type,
            "by_patient": self.by_patient,
        }


@dataclass
class ReportSummaryInfo:
    """报告摘要信息"""
    generated_at: datetime = field(default_factory=datetime.now)
    event_stats: Optional[EventCountStats] = None
    time_range_stats: Optional[TimeRangeStats] = None
    breakpoint_stats: Optional[BreakpointDistributionStats] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at.isoformat(),
            "event_stats": self.event_stats.to_dict() if self.event_stats else {},
            "time_range_stats": self.time_range_stats.to_dict() if self.time_range_stats else {},
            "breakpoint_stats": self.breakpoint_stats.to_dict() if self.breakpoint_stats else {},
        }


class StatisticsCollector:
    """数据统计摘要收集器

    负责从时间线和断点数据中收集统计信息，
    生成各类统计摘要供报告使用。
    """

    def __init__(self):
        """初始化统计收集器"""
        self._event_stats: Optional[EventCountStats] = None
        self._time_range_stats: Optional[TimeRangeStats] = None
        self._breakpoint_stats: Optional[BreakpointDistributionStats] = None

    def collect_event_stats(
        self, timelines: dict[str, AlignedPatientTimeline]
    ) -> EventCountStats:
        """收集事件数量统计

        Args:
            timelines: 所有患者的时间线字典

        Returns:
            事件数量统计对象
        """
        stats = EventCountStats()

        stats.patient_count = len(timelines)

        all_events: list[TimelineEvent] = []
        for timeline in timelines.values():
            all_events.extend(timeline.events)

        stats.total_events = len(all_events)

        # 按类型统计
        for event in all_events:
            if event.event_type == EventType.ORDER:
                stats.order_count += 1
            elif event.event_type == EventType.BILL:
                stats.bill_count += 1
            elif event.event_type == EventType.NURSING:
                stats.nursing_count += 1

        self._event_stats = stats
        return stats

    def collect_time_range_stats(
        self, timelines: dict[str, AlignedPatientTimeline]
    ) -> TimeRangeStats:
        """收集时间覆盖范围统计

        Args:
            timelines: 所有患者的时间线字典

        Returns:
            时间范围统计对象
        """
        stats = TimeRangeStats()

        all_events: list[TimelineEvent] = []
        for timeline in timelines.values():
            all_events.extend(timeline.events)

        if not all_events:
            self._time_range_stats = stats
            return stats

        # 找出最早和最晚事件
        sorted_events = sorted(all_events, key=lambda e: e.event_time)
        stats.earliest_event_time = sorted_events[0].event_time
        stats.latest_event_time = sorted_events[-1].event_time

        # 计算时间跨度
        if stats.earliest_event_time and stats.latest_event_time:
            delta = stats.latest_event_time - stats.earliest_event_time
            stats.duration_hours = delta.total_seconds() / 3600
            stats.duration_days = delta.total_seconds() / 86400

        self._time_range_stats = stats
        return stats

    def collect_breakpoint_stats(
        self, breakpoints: dict[str, list[Breakpoint]]
    ) -> BreakpointDistributionStats:
        """收集断点分布统计

        Args:
            breakpoints: 所有断点字典（患者ID -> 断点列表）

        Returns:
            断点分布统计对象
        """
        stats = BreakpointDistributionStats()

        stats.total_breakpoints = sum(len(bps) for bps in breakpoints.values())

        # 按严重程度统计
        for patient_bps in breakpoints.values():
            for bp in patient_bps:
                if bp.severity == Severity.HIGH:
                    stats.high_severity_count += 1
                elif bp.severity == Severity.MEDIUM:
                    stats.medium_severity_count += 1
                elif bp.severity == Severity.LOW:
                    stats.low_severity_count += 1

                # 按类型统计
                bp_type = bp.breakpoint_type
                stats.by_type[bp_type] = stats.by_type.get(bp_type, 0) + 1

                # 按患者统计
                patient_id = bp.patient_id
                stats.by_patient[patient_id] = stats.by_patient.get(patient_id, 0) + 1

        self._breakpoint_stats = stats
        return stats

    def generate_report_summary(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        breakpoints: dict[str, list[Breakpoint]],
    ) -> ReportSummaryInfo:
        """生成完整报告摘要信息

        Args:
            timelines: 所有患者的时间线字典
            breakpoints: 所有断点字典

        Returns:
            报告摘要信息对象
        """
        summary = ReportSummaryInfo(
            generated_at=datetime.now(),
            event_stats=self.collect_event_stats(timelines),
            time_range_stats=self.collect_time_range_stats(timelines),
            breakpoint_stats=self.collect_breakpoint_stats(breakpoints),
        )
        return summary

    def get_timeline_stats(
        self, timelines: dict[str, AlignedPatientTimeline]
    ) -> TimelineStats:
        """生成兼容旧接口的 TimelineStats 对象

        Args:
            timelines: 所有患者的时间线字典

        Returns:
            TimelineStats 对象
        """
        event_stats = self.collect_event_stats(timelines)
        time_range_stats = self.collect_time_range_stats(timelines)

        return TimelineStats(
            total_events=event_stats.total_events,
            order_count=event_stats.order_count,
            bill_count=event_stats.bill_count,
            nursing_count=event_stats.nursing_count,
            patient_count=event_stats.patient_count,
            time_range_start=time_range_stats.earliest_event_time,
            time_range_end=time_range_stats.latest_event_time,
        )

    def get_summary_dict(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        breakpoints: dict[str, list[Breakpoint]],
    ) -> dict[str, Any]:
        """生成摘要字典（便于序列化）

        Args:
            timelines: 所有患者的时间线字典
            breakpoints: 所有断点字典

        Returns:
            摘要信息字典
        """
        summary = self.generate_report_summary(timelines, breakpoints)
        return summary.to_dict()
