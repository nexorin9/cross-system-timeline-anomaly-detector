"""断点检测算法 - 可疑断点检测核心算法"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import uuid

from src.models import (
    TimelineEvent,
    Breakpoint,
    EventType,
    Severity,
)
from src.aligner import AlignedPatientTimeline


@dataclass
class DetectionThresholds:
    """检测阈值配置"""
    # 时间间隔异常阈值（秒）
    gap_threshold_order_bill: int = 7200  # 医嘱到计费超过2小时为异常
    gap_threshold_order_nursing: int = 14400  # 医嘱到护理超过4小时为异常
    gap_threshold_bill_nursing: int = 7200  # 计费到护理超过2小时为异常

    # 连续同类型事件最大间隔（秒）
    same_type_max_gap: int = 86400  # 24小时

    # 事件顺序矛盾容差（秒）
    order_contradiction_tolerance: int = 60  # 1分钟内的事件不算矛盾

    # 断点评分阈值（基于 calculate_breakpoint_score 计算的分值）
    score_high: int = 70  # 评分 >= 70 为高危
    score_medium: int = 40  # 评分 >= 40 为中危，< 40 为低危

    # 严重程度倍数阈值（用于时间间隔异常判断）
    high_gap_multiplier: float = 2.0  # 间隔超过阈值 * 此倍数为高危
    medium_gap_multiplier: float = 1.5  # 间隔超过阈值 * 此倍数为中危


class BreakpointDetector:
    """可疑断点检测器

    检测时间线中的以下异常类型：
    1. 时间间隔异常：相邻事件时间间隔超过阈值
    2. 事件类型缺失：某类事件长时间缺失
    3. 事件顺序矛盾：事件时间不符合业务逻辑
    """

    def __init__(self, thresholds: Optional[DetectionThresholds] = None):
        """初始化检测器

        Args:
            thresholds: 检测阈值配置，默认使用 DetectionThresholds
        """
        self.thresholds = thresholds or DetectionThresholds()
        self._breakpoint_counter = 0

    def _generate_breakpoint_id(self) -> str:
        """生成唯一断点ID"""
        self._breakpoint_counter += 1
        return f"BP-{self._breakpoint_counter:04d}"

    def _create_breakpoint(
        self,
        patient_id: str,
        severity: Severity,
        breakpoint_type: str,
        description: str,
        related_events: list[TimelineEvent],
        suggestion: str = "",
    ) -> Breakpoint:
        """创建断点对象"""
        return Breakpoint(
            breakpoint_id=self._generate_breakpoint_id(),
            patient_id=patient_id,
            severity=severity,
            breakpoint_type=breakpoint_type,
            description=description,
            related_events=related_events,
            suggestion=suggestion,
            detected_at=datetime.now(),
        )

    def detect_time_gap_anomaly(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
        patient_id: str,
    ) -> Optional[Breakpoint]:
        """检测时间间隔异常

        Args:
            event_a: 前一个事件
            event_b: 后一个事件
            patient_id: 患者ID

        Returns:
            Breakpoint 或 None（无异常时）
        """
        gap_seconds = abs((event_b.event_time - event_a.event_time).total_seconds())

        # 确定事件类型对应的阈值
        types = sorted([event_a.event_type.value, event_b.event_type.value])

        if types == [EventType.BILL.value, EventType.ORDER.value]:
            threshold = self.thresholds.gap_threshold_order_bill
            type_desc = "医嘱与计费"
        elif types == [EventType.NURSING.value, EventType.ORDER.value]:
            threshold = self.thresholds.gap_threshold_order_nursing
            type_desc = "医嘱与护理"
        elif types == [EventType.BILL.value, EventType.NURSING.value]:
            threshold = self.thresholds.gap_threshold_bill_nursing
            type_desc = "计费与护理"
        else:
            threshold = self.thresholds.same_type_max_gap
            type_desc = f"{event_a.event_type.value}与{event_b.event_type.value}"

        # 检查是否超过阈值
        if gap_seconds > threshold:
            # 根据间隔倍数确定严重程度
            gap_ratio = gap_seconds / threshold
            if gap_ratio >= self.thresholds.high_gap_multiplier:
                severity = Severity.HIGH
            elif gap_ratio >= self.thresholds.medium_gap_multiplier:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            gap_hours = gap_seconds / 3600
            description = (
                f"{type_desc}时间间隔异常："
                f"{event_a.event_name}({event_a.event_time.strftime('%H:%M:%S')}) 与 "
                f"{event_b.event_name}({event_b.event_time.strftime('%H:%M:%S')}) "
                f"间隔 {gap_hours:.1f} 小时，超过阈值 {threshold / 3600:.0f} 小时"
            )

            suggestion = (
                f"请核实{type_desc}执行情况：\n"
                f"1. 确认{event_a.event_name}是否已真正执行\n"
                f"2. 确认{event_b.event_name}是否记录完整\n"
                f"3. 如有补录需求，请按医院规定流程处理"
            )

            return self._create_breakpoint(
                patient_id=patient_id,
                severity=severity,
                breakpoint_type="TIME_GAP",
                description=description,
                related_events=[event_a, event_b],
                suggestion=suggestion,
            )

        return None

    def detect_event_type_missing(
        self,
        timeline: AlignedPatientTimeline,
        patient_id: str,
    ) -> list[Breakpoint]:
        """检测事件类型缺失

        检查某类事件在特定时间窗口内是否缺失。

        Args:
            timeline: 对齐后的患者时间线
            patient_id: 患者ID

        Returns:
            检测到的断点列表
        """
        breakpoints = []

        if not timeline.events:
            return breakpoints

        sorted_events = timeline.get_all_sorted()
        first_event = sorted_events[0]
        last_event = sorted_events[-1]

        # 检查医嘱后计费缺失
        if timeline.order_events and not timeline.bill_events:
            # 找到最后一个医嘱
            last_order = max(timeline.order_events, key=lambda e: e.event_time)
            gap_hours = (last_event.event_time - last_order.event_time).total_seconds() / 3600

            if gap_hours > 4:  # 超过4小时无计费
                breakpoints.append(self._create_breakpoint(
                    patient_id=patient_id,
                    severity=Severity.MEDIUM,
                    breakpoint_type="MISSING_BILL",
                    description=(
                        f"医嘱 {last_order.event_name} 执行后超过 {gap_hours:.1f} 小时无计费记录，"
                        f"可能存在计费遗漏"
                    ),
                    related_events=[last_order],
                    suggestion=(
                        "请核查该医嘱是否已执行，如已执行请补计费，"
                        "或确认计费系统接口是否正常"
                    ),
                ))

        # 检查医嘱后护理缺失（针对特定医嘱类型）
        if timeline.order_events and not timeline.nursing_events:
            last_order = max(timeline.order_events, key=lambda e: e.event_time)
            gap_hours = (last_event.event_time - last_order.event_time).total_seconds() / 3600

            # 护理类医嘱（包含"护理"、"输液"、"注射"等关键词）应有护理记录
            nursing_keywords = ["护理", "输液", "注射", "换药", "吸氧", "雾化"]
            if any(kw in last_order.event_name for kw in nursing_keywords) and gap_hours > 2:
                breakpoints.append(self._create_breakpoint(
                    patient_id=patient_id,
                    severity=Severity.MEDIUM,
                    breakpoint_type="MISSING_NURSING",
                    description=(
                        f"护理类医嘱 {last_order.event_name} 执行后超过 {gap_hours:.1f} 小时无护理记录，"
                        f"可能存在记录遗漏"
                    ),
                    related_events=[last_order],
                    suggestion=(
                        "请核查该护理操作是否已执行，如已执行请补录护理记录，"
                        "或确认护理记录系统接口是否正常"
                    ),
                ))

        # 检查长时间无任何事件（患者离院或数据中断）
        if len(sorted_events) >= 2:
            for i in range(len(sorted_events) - 1):
                event_a = sorted_events[i]
                event_b = sorted_events[i + 1]
                gap_seconds = (event_b.event_time - event_a.event_time).total_seconds()

                if gap_seconds > self.thresholds.same_type_max_gap:
                    gap_hours = gap_seconds / 3600
                    breakpoints.append(self._create_breakpoint(
                        patient_id=patient_id,
                        severity=Severity.LOW,
                        breakpoint_type="DATA_GAP",
                        description=(
                            f"患者时间线出现 {gap_hours:.1f} 小时数据空白："
                            f"最后事件 {event_a.event_name}({event_a.event_time.strftime('%H:%M:%S')}) 后 "
                            f"直到 {event_b.event_time.strftime('%H:%M:%S')} 才有新事件"
                        ),
                        related_events=[event_a, event_b],
                        suggestion=(
                            "请确认患者状态（是否在院/离院/转科），"
                            "如数据接口中断请联系信息科处理"
                        ),
                    ))

        return breakpoints

    def detect_sequence_contradiction(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
        patient_id: str,
    ) -> Optional[Breakpoint]:
        """检测事件顺序矛盾

        根据业务逻辑，某些事件顺序是固定的：
        - 计费不应在医嘱之前（除非是预缴费）
        - 护理记录通常与医嘱同步或之后

        Args:
            event_a: 事件A
            event_b: 事件B（时间上在A之后）
            patient_id: 患者ID

        Returns:
            Breakpoint 或 None（无矛盾时）
        """
        # 业务规则：计费通常在医嘱之后
        # 如果计费时间早于医嘱时间超过容差，标记为可疑
        if event_a.event_type == EventType.BILL and event_b.event_type == EventType.ORDER:
            # 计费在医嘱之前
            gap_seconds = (event_a.event_time - event_b.event_time).total_seconds()
            if gap_seconds > self.thresholds.order_contradiction_tolerance:
                # 根据时间差大小确定严重程度
                if gap_seconds > 3600:  # 超过1小时
                    severity = Severity.HIGH
                elif gap_seconds > 600:  # 超过10分钟
                    severity = Severity.MEDIUM
                else:
                    severity = Severity.LOW

                description = (
                    f"计费时间异常："
                    f"{event_a.event_name}(计费时间 {event_a.event_time.strftime('%H:%M:%S')}) "
                    f"早于医嘱 {event_b.event_name}(医嘱时间 {event_b.event_time.strftime('%H:%M:%S')}) "
                    f"相差 {gap_seconds / 60:.0f} 分钟"
                )
                suggestion = (
                    "请核实计费与医嘱时间：\n"
                    "1. 确认是否为预记账或自动计费\n"
                    "2. 确认医嘱下达时间是否正确\n"
                    "3. 如时间有误请按医院规定流程修正"
                )
                return self._create_breakpoint(
                    patient_id=patient_id,
                    severity=severity,
                    breakpoint_type="SEQUENCE_CONTRADICTION",
                    description=description,
                    related_events=[event_a, event_b],
                    suggestion=suggestion,
                )

        return None

    def classify_severity(self, score: int) -> Severity:
        """根据断点评分分类严重程度

        Args:
            score: 断点评分（0-100）

        Returns:
            对应的严重程度
        """
        if score >= self.thresholds.score_high:
            return Severity.HIGH
        elif score >= self.thresholds.score_medium:
            return Severity.MEDIUM
        else:
            return Severity.LOW

    def calculate_breakpoint_score(
        self,
        breakpoint: Breakpoint,
        timeline: AlignedPatientTimeline,
    ) -> int:
        """计算断点评分

        评分维度：
        - 时间间隔异常程度
        - 涉及的事件类型
        - 对业务的影响范围

        Args:
            breakpoint: 断点对象
            timeline: 患者时间线（用于计算影响范围）

        Returns:
            评分（0-100）
        """
        score = 50  # 基础分

        # 根据类型调整分数
        type_scores = {
            "SEQUENCE_CONTRADICTION": 30,  # 顺序矛盾最严重
            "TIME_GAP": 20,
            "MISSING_BILL": 25,
            "MISSING_NURSING": 20,
            "DATA_GAP": 10,
        }
        score += type_scores.get(breakpoint.breakpoint_type, 0)

        # 根据关联事件数量调整
        event_count_bonus = min(len(breakpoint.related_events) * 3, 15)
        score += event_count_bonus

        # 根据事件在时间线中的位置调整（早期事件影响更大）
        if breakpoint.related_events:
            first_event = breakpoint.related_events[0]
            if timeline.events:
                timeline_events_sorted = timeline.get_all_sorted()
                if timeline_events_sorted:
                    position = timeline_events_sorted.index(first_event) / len(timeline_events_sorted)
                    if position < 0.25:  # 时间线前25%
                        score += 10

        # 根据初始严重程度调整（用于二次校准）
        severity_adjustments = {
            Severity.HIGH: 15,
            Severity.MEDIUM: 5,
            Severity.LOW: 0,
        }
        score += severity_adjustments.get(breakpoint.severity, 0)

        return min(score, 100)

    def detect(
        self,
        timeline: AlignedPatientTimeline,
    ) -> list[Breakpoint]:
        """检测患者时间线中的所有断点

        Args:
            timeline: 对齐后的患者时间线

        Returns:
            检测到的断点列表
        """
        if not timeline.events:
            return []

        breakpoints = []
        sorted_events = timeline.get_all_sorted()

        # 1. 检测时间间隔异常
        for i in range(len(sorted_events) - 1):
            event_a = sorted_events[i]
            event_b = sorted_events[i + 1]

            # 检测时间间隔异常
            gap_breakpoint = self.detect_time_gap_anomaly(
                event_a, event_b, timeline.patient_id
            )
            if gap_breakpoint:
                breakpoints.append(gap_breakpoint)

            # 检测顺序矛盾
            contradiction_breakpoint = self.detect_sequence_contradiction(
                event_a, event_b, timeline.patient_id
            )
            if contradiction_breakpoint:
                breakpoints.append(contradiction_breakpoint)

        # 2. 检测事件类型缺失
        missing_breakpoints = self.detect_event_type_missing(timeline, timeline.patient_id)
        breakpoints.extend(missing_breakpoints)

        # 3. 为每个断点计算评分并重新校准严重程度
        for bp in breakpoints:
            bp_score = self.calculate_breakpoint_score(bp, timeline)
            # 存储断点评分到 event_data
            if bp.related_events:
                bp.related_events[0].event_data["breakpoint_score"] = bp_score
            # 根据评分重新校准严重程度
            calibrated_severity = self.classify_severity(bp_score)
            # 如果计算出的严重程度比原定的高，则提升严重程度
            severity_order = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}
            if severity_order[calibrated_severity] > severity_order[bp.severity]:
                bp.severity = calibrated_severity

        return breakpoints

    def detect_all(
        self,
        timelines: dict[str, AlignedPatientTimeline],
    ) -> dict[str, list[Breakpoint]]:
        """检测所有患者时间线的断点

        Args:
            timelines: 所有患者的时间线字典

        Returns:
            dict[str, list[Breakpoint]]: 患者ID -> 断点列表
        """
        # 重置断点计数器，确保每次检测都是从 BP-0001 开始
        self._breakpoint_counter = 0

        all_breakpoints: dict[str, list[Breakpoint]] = {}

        for patient_id, timeline in timelines.items():
            try:
                breakpoints = self.detect(timeline)
                if breakpoints:
                    all_breakpoints[patient_id] = breakpoints
            except Exception as e:
                # 记录错误但继续处理其他患者
                import sys
                print(f"警告: 检测患者 {patient_id} 时出错: {e}", file=sys.stderr)
                continue

        return all_breakpoints

    def get_breakpoint_summary(
        self,
        breakpoints: dict[str, list[Breakpoint]],
    ) -> dict[str, int]:
        """获取断点统计摘要

        Args:
            breakpoints: 所有断点字典

        Returns:
            统计摘要字典
        """
        summary = {
            "total_patients": len(breakpoints),
            "total_breakpoints": sum(len(bps) for bps in breakpoints.values()),
            "high_severity": 0,
            "medium_severity": 0,
            "low_severity": 0,
            "by_type": {},
        }

        for patient_bps in breakpoints.values():
            for bp in patient_bps:
                if bp.severity == Severity.HIGH:
                    summary["high_severity"] += 1
                elif bp.severity == Severity.MEDIUM:
                    summary["medium_severity"] += 1
                elif bp.severity == Severity.LOW:
                    summary["low_severity"] += 1

                bp_type = bp.breakpoint_type
                summary["by_type"][bp_type] = summary["by_type"].get(bp_type, 0) + 1

        return summary
