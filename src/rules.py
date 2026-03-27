"""规则引擎 - 业务规则引擎用于检测特定类型断点"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Callable

from src.models import (
    TimelineEvent,
    Breakpoint,
    EventType,
    Severity,
)


@dataclass
class RuleConfig:
    """规则配置基类"""
    enabled: bool = True
    severity: Severity = Severity.MEDIUM
    tolerance_seconds: int = 60  # 容差时间（秒）


@dataclass
class OrderBillRuleConfig(RuleConfig):
    """医嘱-计费一致性规则配置"""
    max_gap_seconds: int = 7200  # 医嘱到计费最大间隔（2小时）
    min_gap_seconds: int = 0  # 最小间隔（秒），防止负数
    allow_pre_billing: bool = True  # 是否允许预记账（计费早于医嘱）
    pre_billing_max_seconds: int = 3600  # 预记账最大提前时间（1小时）


@dataclass
class NursingOrderRuleConfig(RuleConfig):
    """护理-医嘱一致性规则配置"""
    max_gap_seconds: int = 14400  # 医嘱到护理最大间隔（4小时）
    min_gap_seconds: int = 0  # 最小间隔
    nursing_keywords: list[str] = field(default_factory=lambda: ["护理", "输液", "注射", "换药", "吸氧", "雾化"])


@dataclass
class SequenceRuleConfig(RuleConfig):
    """事件顺序矛盾规则配置"""
    contradiction_tolerance_seconds: int = 60  # 顺序矛盾容差
    # 允许的事件顺序：key是后发生的事件类型，value是允许在此之前发生的事件类型列表
    allowed_preceding: dict[str, list[str]] = field(default_factory=lambda: {
        EventType.BILL.value: [EventType.ORDER.value],  # 计费可以紧跟医嘱
        EventType.NURSING.value: [EventType.ORDER.value, EventType.BILL.value],  # 护理可以紧跟医嘱或计费
    })


@dataclass
class RuleResult:
    """规则检测结果"""
    rule_name: str
    passed: bool
    severity: Severity = Severity.LOW
    description: str = ""
    suggestion: str = ""
    related_events: list[TimelineEvent] = field(default_factory=list)
    breakpoint_type: str = ""


class BaseRule(ABC):
    """规则基类

    所有业务规则都继承此类，实现 detect 方法进行检测。
    """

    def __init__(self, config: Optional[RuleConfig] = None):
        """初始化规则

        Args:
            config: 规则配置，默认使用 RuleConfig
        """
        self.config = config or RuleConfig()

    @property
    @abstractmethod
    def name(self) -> str:
        """规则名称"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """规则描述"""
        pass

    @abstractmethod
    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> Optional[RuleResult]:
        """检测规则是否违反

        Args:
            event_a: 前一个事件
            event_b: 后一个事件（时间上在event_a之后）

        Returns:
            RuleResult 或 None（规则未触发）
        """
        pass

    def is_enabled(self) -> bool:
        """检查规则是否启用"""
        return self.config.enabled


class OrderBillConsistencyRule(BaseRule):
    """医嘱-计费一致性规则

    检测医嘱和计费之间的时间间隔是否合理。
    业务逻辑：
    - 正常情况下：计费应在医嘱之后，但不超过最大间隔
    - 允许预记账：计费可以早于医嘱，但不超过预记账最大提前时间
    """

    def __init__(self, config: Optional[OrderBillRuleConfig] = None):
        if config is None:
            config = OrderBillRuleConfig()
        super().__init__(config)
        self._config = config  # 类型提示

    @property
    def name(self) -> str:
        return "OrderBillConsistency"

    @property
    def description(self) -> str:
        return "医嘱与计费时间一致性规则"

    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> Optional[RuleResult]:
        """检测医嘱-计费一致性

        Args:
            event_a: 事件A（可能是医嘱或计费）
            event_b: 事件B（可能是计费或医嘱）

        Returns:
            RuleResult 或 None
        """
        # 确保是医嘱-计费相关
        types = {event_a.event_type, event_b.event_type}
        if EventType.ORDER not in types or EventType.BILL not in types:
            return None

        # 确定谁是医嘱，谁是计费
        if event_a.event_type == EventType.BILL:
            bill_event = event_a
            order_event = event_b
        else:
            bill_event = event_b
            order_event = event_a

        gap_seconds = (bill_event.event_time - order_event.event_time).total_seconds()

        # 情况1：计费早于医嘱（预记账）
        if gap_seconds < 0:
            if not self._config.allow_pre_billing:
                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.HIGH,
                    description=(
                        f"计费早于医嘱：{bill_event.event_name}({bill_event.event_time.strftime('%H:%M:%S')}) "
                        f"先于医嘱 {order_event.event_name}({order_event.event_time.strftime('%H:%M:%S')})，不允许预记账"
                    ),
                    suggestion="请确认是否为预记账操作，如非预记账请核实计费时间是否正确",
                    related_events=[bill_event, order_event],
                    breakpoint_type="PRE_BILLING",
                )

            pre_billing_seconds = abs(gap_seconds)
            if pre_billing_seconds > self._config.pre_billing_max_seconds:
                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.HIGH,
                    description=(
                        f"预记账时间异常：计费 {bill_event.event_name} 早于医嘱 {order_event.event_name} "
                        f"{pre_billing_seconds / 3600:.1f} 小时，超过最大预记账时间 "
                        f"{self._config.pre_billing_max_seconds / 3600:.0f} 小时"
                    ),
                    suggestion="请核实预记账操作是否合规，如超时需按医院规定流程处理",
                    related_events=[bill_event, order_event],
                    breakpoint_type="PRE_BILLING_TIMEOUT",
                )

        # 情况2：计费晚于医嘱
        else:
            # 检查是否小于最小间隔（同时发生，容差内视为正常）
            if gap_seconds < self._config.min_gap_seconds:
                return None  # 容差内，正常

            # 检查是否超过最大间隔
            if gap_seconds > self._config.max_gap_seconds:
                gap_hours = gap_seconds / 3600
                max_hours = self._config.max_gap_seconds / 3600
                severity = Severity.HIGH if gap_seconds > self._config.max_gap_seconds * 1.5 else Severity.MEDIUM

                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=severity,
                    description=(
                        f"医嘱到计费间隔异常：医嘱 {order_event.event_name} "
                        f"({order_event.event_time.strftime('%H:%M:%S')}) 到计费 {bill_event.event_name} "
                        f"({bill_event.event_time.strftime('%H:%M:%S')}) 间隔 {gap_hours:.1f} 小时，"
                        f"超过阈值 {max_hours:.0f} 小时"
                    ),
                    suggestion=(
                        "请核实计费与医嘱执行情况：\n"
                        "1. 确认医嘱是否已执行\n"
                        "2. 确认计费是否遗漏\n"
                        "3. 如有补录需求，请按医院规定流程处理"
                    ),
                    related_events=[order_event, bill_event],
                    breakpoint_type="ORDER_BILL_GAP",
                )

        return None


class NursingOrderConsistencyRule(BaseRule):
    """护理-医嘱一致性规则

    检测护理记录和医嘱之间的时间间隔是否合理。
    业务逻辑：
    - 护理记录通常在医嘱之后不久发生
    - 特定护理类医嘱（护理、输液、注射等）应有对应的护理记录
    """

    def __init__(self, config: Optional[NursingOrderRuleConfig] = None):
        if config is None:
            config = NursingOrderRuleConfig()
        super().__init__(config)
        self._config = config

    @property
    def name(self) -> str:
        return "NursingOrderConsistency"

    @property
    def description(self) -> str:
        return "护理记录与医嘱时间一致性规则"

    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> Optional[RuleResult]:
        """检测护理-医嘱一致性

        Args:
            event_a: 事件A
            event_b: 事件B

        Returns:
            RuleResult 或 None
        """
        # 确保是护理-医嘱相关
        types = {event_a.event_type, event_b.event_type}
        if EventType.ORDER not in types or EventType.NURSING not in types:
            return None

        # 确定谁是护理，谁是医嘱
        if event_a.event_type == EventType.NURSING:
            nursing_event = event_a
            order_event = event_b
        else:
            nursing_event = event_b
            order_event = event_a

        gap_seconds = (nursing_event.event_time - order_event.event_time).total_seconds()

        # 护理记录早于医嘱（异常）
        if gap_seconds < 0:
            pre_seconds = abs(gap_seconds)
            if pre_seconds > self._config.tolerance_seconds:
                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.HIGH,
                    description=(
                        f"护理记录时间异常：护理 {nursing_event.event_name} "
                        f"({nursing_event.event_time.strftime('%H:%M:%S')}) "
                        f"早于医嘱 {order_event.event_name} "
                        f"({order_event.event_time.strftime('%H:%M:%S')}) "
                        f"相差 {pre_seconds / 60:.0f} 分钟"
                    ),
                    suggestion="请核实护理记录时间是否正确，如时间有误请按医院规定流程修正",
                    related_events=[nursing_event, order_event],
                    breakpoint_type="NURSING_BEFORE_ORDER",
                )

        # 护理记录晚于医嘱
        else:
            # 小于最小间隔，视为正常（同时执行）
            if gap_seconds < self._config.min_gap_seconds:
                return None

            # 检查是否超过最大间隔
            if gap_seconds > self._config.max_gap_seconds:
                gap_hours = gap_seconds / 3600
                max_hours = self._config.max_gap_seconds / 3600
                severity = Severity.HIGH if gap_seconds > self._config.max_gap_seconds * 1.5 else Severity.MEDIUM

                # 检查是否是护理类医嘱
                is_nursing_type = any(
                    kw in order_event.event_name
                    for kw in self._config.nursing_keywords
                )

                if is_nursing_type:
                    description = (
                        f"护理类医嘱执行延迟：{order_event.event_name} "
                        f"({order_event.event_time.strftime('%H:%M:%S')}) 到护理记录 "
                        f"{nursing_event.event_name} ({nursing_event.event_time.strftime('%H:%M:%S')}) "
                        f"间隔 {gap_hours:.1f} 小时，超过阈值 {max_hours:.0f} 小时"
                    )
                    bp_type = "NURSING_DELAY"
                else:
                    description = (
                        f"医嘱到护理记录间隔异常：医嘱 {order_event.event_name} "
                        f"({order_event.event_time.strftime('%H:%M:%S')}) 到护理 "
                        f"{nursing_event.event_name} ({nursing_event.event_time.strftime('%H:%M:%S')}) "
                        f"间隔 {gap_hours:.1f} 小时，超过阈值 {max_hours:.0f} 小时"
                    )
                    bp_type = "ORDER_NURSING_GAP"

                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=severity,
                    description=description,
                    suggestion=(
                        "请核实护理执行情况：\n"
                        "1. 确认医嘱是否已执行\n"
                        "2. 确认护理记录是否完整\n"
                        "3. 如有补录需求，请按医院规定流程处理"
                    ),
                    related_events=[order_event, nursing_event],
                    breakpoint_type=bp_type,
                )

        return None


class SequenceContradictionRule(BaseRule):
    """事件顺序矛盾规则

    检测事件时间顺序是否符合业务逻辑。
    业务规则：
    - 计费不应在医嘱之前（除非是预记账，在容差范围内）
    - 护理记录通常不应在医嘱之前
    - 同类事件不应在极短时间内重复（防止时间错误）
    """

    def __init__(self, config: Optional[SequenceRuleConfig] = None):
        if config is None:
            config = SequenceRuleConfig()
        super().__init__(config)
        self._config = config

    @property
    def name(self) -> str:
        return "SequenceContradiction"

    @property
    def description(self) -> str:
        return "事件顺序矛盾检测规则"

    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> Optional[RuleResult]:
        """检测顺序矛盾

        Args:
            event_a: 事件A
            event_b: 事件B

        Returns:
            RuleResult 或 None
        """
        # 跳过同一类型事件
        if event_a.event_type == event_b.event_type:
            return None

        gap_seconds = (event_b.event_time - event_a.event_time).total_seconds()

        # 容差内不视为矛盾
        if abs(gap_seconds) <= self._config.contradiction_tolerance_seconds:
            return None

        # 检查：计费是否在医嘱之前（超出容差）
        if event_a.event_type == EventType.BILL and event_b.event_type == EventType.ORDER:
            if gap_seconds < 0:  # 计费确实在医嘱之前
                pre_seconds = abs(gap_seconds)
                # 如果允许预记账且在预记账容差内，不视为矛盾
                if self._config.allow_pre_billing if hasattr(self._config, 'allow_pre_billing') else False:
                    if pre_seconds <= 3600:  # 1小时内的预记账容差
                        return None

                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.HIGH,
                    description=(
                        f"计费-医嘱顺序矛盾：{event_a.event_name} "
                        f"({event_a.event_time.strftime('%H:%M:%S')}) 计费时间早于 "
                        f"{event_b.event_name} 医嘱时间 ({event_b.event_time.strftime('%H:%M:%S')}) "
                        f"相差 {pre_seconds / 60:.0f} 分钟"
                    ),
                    suggestion=(
                        "请核实计费与医嘱时间：\n"
                        "1. 确认是否为预记账/自动计费\n"
                        "2. 确认医嘱下达时间是否正确\n"
                        "3. 如时间有误请按医院规定流程修正"
                    ),
                    related_events=[event_a, event_b],
                    breakpoint_type="BILL_ORDER_CONTRADICTION",
                )

        # 检查：护理是否在医嘱之前
        if event_a.event_type == EventType.NURSING and event_b.event_type == EventType.ORDER:
            if gap_seconds < 0:
                pre_seconds = abs(gap_seconds)
                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.HIGH,
                    description=(
                        f"护理-医嘱顺序矛盾：{event_a.event_name} "
                        f"({event_a.event_time.strftime('%H:%M:%S')}) 护理记录时间早于 "
                        f"{event_b.event_name} 医嘱时间 ({event_b.event_time.strftime('%H:%M:%S')}) "
                        f"相差 {pre_seconds / 60:.0f} 分钟"
                    ),
                    suggestion=(
                        "请核实护理记录时间是否正确：\n"
                        "1. 确认护理操作实际发生时间\n"
                        "2. 如为补录请按医院规定流程\n"
                        "3. 如时间有误请修正"
                    ),
                    related_events=[event_a, event_b],
                    breakpoint_type="NURSING_ORDER_CONTRADICTION",
                )

        return None


class DuplicateEventRule(BaseRule):
    """重复事件规则

    检测是否存在时间上过于接近的同类事件（可能是数据重复录入）。
    """

    def __init__(self, tolerance_seconds: int = 60, enabled: bool = True):
        config = RuleConfig(enabled=enabled, tolerance_seconds=tolerance_seconds)
        super().__init__(config)

    @property
    def name(self) -> str:
        return "DuplicateEvent"

    @property
    def description(self) -> str:
        return "重复事件检测规则"

    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> Optional[RuleResult]:
        """检测重复事件

        Args:
            event_a: 事件A
            event_b: 事件B

        Returns:
            RuleResult 或 None
        """
        # 只检查同类事件
        if event_a.event_type != event_b.event_type:
            return None

        # 跳过相同ID的事件
        if event_a.event_id == event_b.event_id:
            return None

        gap_seconds = abs((event_b.event_time - event_a.event_time).total_seconds())

        # 如果间隔小于容差，且事件名称相同，可能是重复
        if gap_seconds <= self.config.tolerance_seconds:
            if event_a.event_name == event_b.event_name:
                return RuleResult(
                    rule_name=self.name,
                    passed=False,
                    severity=Severity.LOW,
                    description=(
                        f"可能存在重复事件：{event_a.event_name} 在 "
                        f"{event_a.event_time.strftime('%H:%M:%S')} 和 "
                        f"{event_b.event_time.strftime('%H:%M:%S')} 出现，"
                        f"间隔 {gap_seconds:.0f} 秒"
                    ),
                    suggestion="请核实是否为同一操作的重复记录，如是请合并或删除重复项",
                    related_events=[event_a, event_b],
                    breakpoint_type="DUPLICATE_EVENT",
                )

        return None


class RuleEngine:
    """规则匹配引擎

    管理和执行所有业务规则。
    """

    def __init__(self):
        """初始化规则引擎"""
        self._rules: list[BaseRule] = []
        self._rule_by_name: dict[str, BaseRule] = {}

    def add_rule(self, rule: BaseRule) -> "RuleEngine":
        """添加规则

        Args:
            rule: 规则实例

        Returns:
            self（支持链式调用）
        """
        self._rules.append(rule)
        self._rule_by_name[rule.name] = rule
        return self

    def remove_rule(self, rule_name: str) -> bool:
        """移除规则

        Args:
            rule_name: 规则名称

        Returns:
            是否成功移除
        """
        if rule_name in self._rule_by_name:
            rule = self._rule_by_name[rule_name]
            self._rules.remove(rule)
            del self._rule_by_name[rule_name]
            return True
        return False

    def get_rule(self, rule_name: str) -> Optional[BaseRule]:
        """获取规则

        Args:
            rule_name: 规则名称

        Returns:
            规则实例或 None
        """
        return self._rule_by_name.get(rule_name)

    def detect(
        self,
        event_a: TimelineEvent,
        event_b: TimelineEvent,
    ) -> list[RuleResult]:
        """对事件对执行所有规则

        Args:
            event_a: 事件A
            event_b: 事件B

        Returns:
            触发的规则结果列表
        """
        results = []
        for rule in self._rules:
            if rule.is_enabled():
                result = rule.detect(event_a, event_b)
                if result and not result.passed:
                    results.append(result)
        return results

    def detect_all(
        self,
        events: list[TimelineEvent],
    ) -> list[RuleResult]:
        """对事件序列执行所有规则

        Args:
            events: 按时间排序的事件列表

        Returns:
            所有触发的规则结果列表
        """
        all_results = []
        for i in range(len(events) - 1):
            results = self.detect(events[i], events[i + 1])
            all_results.extend(results)
        return all_results

    def results_to_breakpoints(
        self,
        results: list[RuleResult],
        patient_id: str,
    ) -> list[Breakpoint]:
        """将规则结果转换为断点

        Args:
            results: 规则结果列表
            patient_id: 患者ID

        Returns:
            断点列表
        """
        breakpoints = []
        for i, result in enumerate(results):
            bp = Breakpoint(
                breakpoint_id=f"BP-R{i + 1:04d}",
                patient_id=patient_id,
                severity=result.severity,
                breakpoint_type=result.breakpoint_type,
                description=result.description,
                related_events=result.related_events,
                suggestion=result.suggestion,
                detected_at=datetime.now(),
            )
            breakpoints.append(bp)
        return breakpoints

    def list_rules(self) -> list[tuple[str, str, bool]]:
        """列出所有规则

        Returns:
            list[tuple[规则名, 描述, 是否启用]]
        """
        return [(r.name, r.description, r.is_enabled()) for r in self._rules]


# 默认规则引擎工厂
def create_default_rule_engine() -> RuleEngine:
    """创建默认规则引擎

    包含所有默认规则。

    Returns:
        配置好的规则引擎
    """
    engine = RuleEngine()

    # 添加医嘱-计费一致性规则
    engine.add_rule(OrderBillConsistencyRule())

    # 添加护理-医嘱一致性规则
    engine.add_rule(NursingOrderConsistencyRule())

    # 添加顺序矛盾规则
    engine.add_rule(SequenceContradictionRule())

    # 添加重复事件规则
    engine.add_rule(DuplicateEventRule(tolerance_seconds=60))

    return engine
