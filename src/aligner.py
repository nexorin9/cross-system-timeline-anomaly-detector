"""时间线对齐引擎 - 多系统时间线对齐核心逻辑"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from src.models import TimelineEvent, EventType


@dataclass
class AlignedPatientTimeline:
    """对齐后的患者时间线"""
    patient_id: str
    events: list[TimelineEvent] = field(default_factory=list)
    order_events: list[TimelineEvent] = field(default_factory=list)
    bill_events: list[TimelineEvent] = field(default_factory=list)
    nursing_events: list[TimelineEvent] = field(default_factory=list)

    def add_event(self, event: TimelineEvent):
        """添加事件并维护分类列表"""
        self.events.append(event)
        if event.event_type == EventType.ORDER:
            self.order_events.append(event)
        elif event.event_type == EventType.BILL:
            self.bill_events.append(event)
        elif event.event_type == EventType.NURSING:
            self.nursing_events.append(event)

    def get_all_sorted(self) -> list[TimelineEvent]:
        """获取按时间排序的所有事件"""
        return sorted(self.events, key=lambda e: e.event_time)


@dataclass
class TimelineAlignerConfig:
    """时间线对齐配置"""
    order_bill_gap_max: int = 3600  # 医嘱与计费最大间隔（秒）
    order_nursing_gap_max: int = 7200  # 医嘱与护理最大间隔（秒）
    bill_nursing_gap_max: int = 3600  # 计费与护理最大间隔（秒）


class TimelineAligner:
    """多系统时间线对齐器

    负责将来自不同系统（医嘱、计费、护理）的事件
    按患者ID和时间进行对齐，生成统一的时间线视图。
    """

    def __init__(self, config: Optional[TimelineAlignerConfig] = None):
        """初始化对齐器

        Args:
            config: 对齐配置，默认使用 TimelineAlignerConfig
        """
        self.config = config or TimelineAlignerConfig()

    def normalize_timestamp(self, event: TimelineEvent) -> TimelineEvent:
        """时间戳归一化处理

        确保时间戳精度一致，统一到秒级别。

        Args:
            event: 输入事件

        Returns:
            归一化后的事件（返回新对象，保留原对象不变）
        """
        # TimelineEvent.event_time 已经是 datetime，这里仅做精度确保
        # 实际上 datetime 对象本身没有"精度"概念，毫秒信息已在其中
        # 此方法为扩展预留
        return event

    def align_by_patient(
        self, events: list[TimelineEvent]
    ) -> dict[str, AlignedPatientTimeline]:
        """基于患者ID对齐事件

        将所有事件按患者ID分组，生成独立的时间线。

        Args:
            events: 所有事件列表

        Returns:
            dict[str, AlignedPatientTimeline]: 患者ID -> 对齐后时间线的映射
        """
        patient_timelines: dict[str, AlignedPatientTimeline] = defaultdict(
            lambda: AlignedPatientTimeline(patient_id="")
        )

        for event in events:
            if not event.patient_id:
                continue

            if patient_timelines[event.patient_id].patient_id == "":
                patient_timelines[event.patient_id].patient_id = event.patient_id

            patient_timelines[event.patient_id].add_event(event)

        # 对每个患者的时间线按时间排序
        for patient_id, timeline in patient_timelines.items():
            timeline.events = sorted(timeline.events, key=lambda e: e.event_time)
            timeline.order_events = sorted(timeline.order_events, key=lambda e: e.event_time)
            timeline.bill_events = sorted(timeline.bill_events, key=lambda e: e.event_time)
            timeline.nursing_events = sorted(timeline.nursing_events, key=lambda e: e.event_time)

        return dict(patient_timelines)

    def align_by_time_window(
        self,
        timeline: AlignedPatientTimeline,
        window_seconds: int = 300,
    ) -> list[list[TimelineEvent]]:
        """基于时间窗口切分事件序列

        将连续的事件按固定时间窗口分组，便于检测异常间隔。

        Args:
            timeline: 对齐后的患者时间线
            window_seconds: 时间窗口大小（秒），默认5分钟

        Returns:
            list[list[TimelineEvent]]: 时间窗口分组的 собы列表
        """
        if not timeline.events:
            return []

        sorted_events = timeline.get_all_sorted()
        windows: list[list[TimelineEvent]] = []
        current_window: list[TimelineEvent] = [sorted_events[0]]
        window_start = sorted_events[0].event_time

        for event in sorted_events[1:]:
            if event.event_time - window_start <= timedelta(seconds=window_seconds):
                current_window.append(event)
            else:
                windows.append(current_window)
                current_window = [event]
                window_start = event.event_time

        if current_window:
            windows.append(current_window)

        return windows

    def correlate_events(
        self,
        order_event: TimelineEvent,
        bill_events: list[TimelineEvent],
        nursing_events: list[TimelineEvent],
    ) -> dict[str, list[TimelineEvent]]:
        """跨系统事件关联

        根据时间相近原则，将计费和护理事件与医嘱事件关联。

        Args:
            order_event: 医嘱事件
            bill_events: 计费事件列表
            nursing_events: 护理事件列表

        Returns:
            dict[str, list[TimelineEvent]]: 关联的事件列表
            - "bills": 关联的计费事件
            - "nursing": 关联的护理事件
        """
        correlated: dict[str, list[TimelineEvent]] = {
            "bills": [],
            "nursing": [],
        }

        # 关联计费事件（基于时间窗口）
        for bill in bill_events:
            gap = abs((bill.event_time - order_event.event_time).total_seconds())
            if gap <= self.config.order_bill_gap_max:
                correlated["bills"].append(bill)

        # 关联护理事件（基于时间窗口）
        for nursing in nursing_events:
            gap = abs((nursing.event_time - order_event.event_time).total_seconds())
            if gap <= self.config.order_nursing_gap_max:
                correlated["nursing"].append(nursing)

        return correlated

    def get_cross_system_pairs(
        self,
        timeline: AlignedPatientTimeline,
    ) -> list[tuple[TimelineEvent, TimelineEvent, str]]:
        """获取跨系统事件对

        找出时间线中所有来自不同系统的相邻事件对。

        Args:
            timeline: 对齐后的患者时间线

        Returns:
            list[tuple[TimelineEvent, TimelineEvent, str]]:
            - 第一个元素：事件A
            - 第二个元素：事件B
            - 第三个元素：关系类型（"order_bill", "order_nursing", "bill_nursing"）
        """
        pairs: list[tuple[TimelineEvent, TimelineEvent, str]] = []
        sorted_events = timeline.get_all_sorted()

        for i in range(len(sorted_events) - 1):
            event_a = sorted_events[i]
            event_b = sorted_events[i + 1]

            # 跳过同一系统的事件
            if event_a.event_type == event_b.event_type:
                continue

            # 确定关系类型（按字母序以保持一致性）
            types = tuple(sorted([event_a.event_type.value, event_b.event_type.value]))
            if types == (EventType.BILL.value, EventType.ORDER.value):
                pairs.append((event_a, event_b, "order_bill"))
            elif types == (EventType.NURSING.value, EventType.ORDER.value):
                pairs.append((event_a, event_b, "order_nursing"))
            elif types == (EventType.BILL.value, EventType.NURSING.value):
                pairs.append((event_a, event_b, "bill_nursing"))

        return pairs

    def get_time_gap(
        self, event_a: TimelineEvent, event_b: TimelineEvent
    ) -> float:
        """计算两个事件的时间间隔（秒）"""
        return abs((event_b.event_time - event_a.event_time).total_seconds())

    def align(
        self, events: list[TimelineEvent]
    ) -> dict[str, AlignedPatientTimeline]:
        """统一对齐入口

        执行完整的时间线对齐流程：
        1. 时间戳归一化
        2. 按患者ID分组
        3. 每组内按时间排序

        Args:
            events: 所有事件列表

        Returns:
            dict[str, AlignedPatientTimeline]: 患者ID -> 对齐后时间线的映射
        """
        # 1. 时间戳归一化
        normalized_events = [self.normalize_timestamp(e) for e in events]

        # 2. 按患者ID对齐
        return self.align_by_patient(normalized_events)

    def get_patient_ids(self, timelines: dict[str, AlignedPatientTimeline]) -> list[str]:
        """获取所有患者ID列表"""
        return list(timelines.keys())

    def get_event_count_by_type(
        self, timeline: AlignedPatientTimeline
    ) -> dict[str, int]:
        """获取各类型事件数量"""
        return {
            "order": len(timeline.order_events),
            "bill": len(timeline.bill_events),
            "nursing": len(timeline.nursing_events),
            "total": len(timeline.events),
        }

    def get_time_range(
        self, timeline: AlignedPatientTimeline
    ) -> tuple[Optional[datetime], Optional[datetime]]:
        """获取时间线的时间范围

        Returns:
            tuple[datetime, datetime]: (最早时间, 最晚时间)
        """
        if not timeline.events:
            return None, None

        sorted_events = timeline.get_all_sorted()
        return sorted_events[0].event_time, sorted_events[-1].event_time

    def filter_by_patient_ids(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        patient_ids: list[str],
    ) -> dict[str, AlignedPatientTimeline]:
        """按患者ID列表筛选时间线

        Args:
            timelines: 所有患者时间线
            patient_ids: 要保留的患者ID列表

        Returns:
            dict[str, AlignedPatientTimeline]: 筛选后的时间线
        """
        patient_id_set = set(patient_ids)
        return {pid: timeline for pid, timeline in timelines.items() if pid in patient_id_set}

    def exclude_patient_ids(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        exclude_ids: list[str],
    ) -> dict[str, AlignedPatientTimeline]:
        """排除指定患者ID的时间线

        Args:
            timelines: 所有患者时间线
            exclude_ids: 要排除的患者ID列表

        Returns:
            dict[str, AlignedPatientTimeline]: 筛选后的时间线
        """
        exclude_set = set(exclude_ids)
        return {pid: timeline for pid, timeline in timelines.items() if pid not in exclude_set}

    def get_patient_timeline(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        patient_id: str,
    ) -> Optional[AlignedPatientTimeline]:
        """获取单个患者的时间线

        Args:
            timelines: 所有患者时间线
            patient_id: 患者ID

        Returns:
            AlignedPatientTimeline: 患者时间线，不存在则返回 None
        """
        return timelines.get(patient_id)

    def isolate_patient(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        patient_id: str,
    ) -> tuple[AlignedPatientTimeline, dict[str, AlignedPatientTimeline]]:
        """隔离单个患者时间线

        将指定患者的时间线分离出来，其余患者作为剩余数据返回。

        Args:
            timelines: 所有患者时间线
            patient_id: 要隔离的患者ID

        Returns:
            tuple: (隔离的患者时间线, 其余患者时间线字典)
        """
        isolated = timelines.get(patient_id)
        others = {pid: tl for pid, tl in timelines.items() if pid != patient_id}
        return isolated, others

    def get_patients_with_events(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        min_event_count: int = 1,
    ) -> list[str]:
        """获取事件数量达到指定阈值的患者ID列表

        Args:
            timelines: 所有患者时间线
            min_event_count: 最少事件数量

        Returns:
            list[str]: 符合条件的患者ID列表
        """
        return [
            pid for pid, tl in timelines.items()
            if len(tl.events) >= min_event_count
        ]

    def get_patients_with_breakpoints(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        breakpoints: dict[str, list],
        min_severity: Optional[str] = None,
    ) -> list[str]:
        """获取有断点的患者ID列表

        Args:
            timelines: 所有患者时间线
            breakpoints: 断点字典 {patient_id: [breakpoints]}
            min_severity: 最低严重程度（如 "MEDIUM" 表示只返回中危及以上的）

        Returns:
            list[str]: 符合条件的患者ID列表
        """
        severity_order = ["LOW", "MEDIUM", "HIGH"]
        min_idx = severity_order.index(min_severity) if min_severity else 0

        result = []
        for pid, bps in breakpoints.items():
            if not bps:
                continue
            if min_severity:
                max_severity_idx = max(
                    severity_order.index(bp.severity.value) for bp in bps
                )
                if max_severity_idx >= min_idx:
                    result.append(pid)
            else:
                result.append(pid)
        return result

    def aggregate_statistics(
        self,
        timelines: dict[str, AlignedPatientTimeline],
    ) -> dict:
        """生成多患者汇总统计信息

        Args:
            timelines: 所有患者时间线

        Returns:
            dict: 汇总统计信息
        """
        if not timelines:
            return {
                "total_patients": 0,
                "total_events": 0,
                "total_orders": 0,
                "total_bills": 0,
                "total_nursing": 0,
                "time_range": (None, None),
                "patient_event_counts": {},
                "avg_events_per_patient": 0,
            }

        total_patients = len(timelines)
        total_events = sum(len(tl.events) for tl in timelines.values())
        total_orders = sum(len(tl.order_events) for tl in timelines.values())
        total_bills = sum(len(tl.bill_events) for tl in timelines.values())
        total_nursing = sum(len(tl.nursing_events) for tl in timelines.values())

        # 时间范围
        all_times = []
        for tl in timelines.values():
            for e in tl.events:
                all_times.append(e.event_time)

        time_range = (min(all_times), max(all_times)) if all_times else (None, None)

        # 每位患者的事件数
        patient_event_counts = {
            pid: len(tl.events) for pid, tl in timelines.items()
        }

        return {
            "total_patients": total_patients,
            "total_events": total_events,
            "total_orders": total_orders,
            "total_bills": total_bills,
            "total_nursing": total_nursing,
            "time_range": time_range,
            "patient_event_counts": patient_event_counts,
            "avg_events_per_patient": total_events / total_patients if total_patients > 0 else 0,
        }

    def group_timelines_by_time_window(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        window_seconds: int = 86400,  # 默认 1 天
    ) -> dict[str, list[dict]]:
        """将所有患者时间线按时间窗口分组

        用于批量处理时的时间切片。

        Args:
            timelines: 所有患者时间线
            window_seconds: 时间窗口大小（秒），默认 1 天

        Returns:
            dict[str, list[dict]]: 时间窗口 key -> [{patient_id, events}] 列表
        """
        windows: dict[str, list[dict]] = defaultdict(list)

        for patient_id, timeline in timelines.items():
            if not timeline.events:
                continue

            sorted_events = timeline.get_all_sorted()
            window_start = sorted_events[0].event_time.replace(
                hour=0, minute=0, second=0, microsecond=0
            )

            for event in sorted_events:
                window_key = window_start.strftime("%Y-%m-%d")
                windows[window_key].append({
                    "patient_id": patient_id,
                    "event": event,
                })

                # 检查是否进入下一天
                event_day = event.event_time.replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
                if event_day > window_start:
                    window_start = event_day
                    window_key = window_start.strftime("%Y-%m-%d")

        return dict(windows)
