"""报告生成器 - 时序矛盾报告生成"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.models import Breakpoint, Severity, TimelineEvent


@dataclass
class ReportMetadata:
    """报告元数据"""
    generated_at: datetime = None
    total_patients: int = 0
    total_events: int = 0
    total_breakpoints: int = 0
    high_severity_count: int = 0
    medium_severity_count: int = 0
    low_severity_count: int = 0
    time_range_start: Optional[datetime] = None
    time_range_end: Optional[datetime] = None

    def __post_init__(self):
        if self.generated_at is None:
            self.generated_at = datetime.now()


class ReportGenerator:
    """时序矛盾报告生成器

    生成跨系统时间线可疑断点的分析报告。
    支持 Markdown 格式输出。
    """

    def __init__(self):
        """初始化报告生成器"""
        self.metadata: Optional[ReportMetadata] = None
        self.breakpoints: list[Breakpoint] = []
        self._breakpoint_counter = 0

    def set_metadata(self, metadata: ReportMetadata):
        """设置报告元数据

        Args:
            metadata: 报告元数据
        """
        self.metadata = metadata

    def set_breakpoints(self, breakpoints: list[Breakpoint]):
        """设置断点列表

        Args:
            breakpoints: 断点列表
        """
        self.breakpoints = breakpoints

    def generate_breakpoint_summary(self) -> str:
        """生成断点摘要

        Returns:
            Markdown 格式的断点摘要
        """
        if not self.metadata:
            return "**暂无数据**"

        summary_lines = [
            "## 📊 检测结果摘要\n",
            f"- **检测时间**: {self.metadata.generated_at.strftime('%Y-%m-%d %H:%M:%S')}",
            f"- **涉及患者数**: {self.metadata.total_patients}",
            f"- **事件总数**: {self.metadata.total_events}",
            f"- **检出断点数**: {self.metadata.total_breakpoints}",
            "",
            "### 按严重程度分类\n",
            f"- 🔴 高危: {self.metadata.high_severity_count}",
            f"- 🟡 中危: {self.metadata.medium_severity_count}",
            f"- 🟢 低危: {self.metadata.low_severity_count}",
            "",
        ]

        # 时间范围
        if self.metadata.time_range_start and self.metadata.time_range_end:
            summary_lines.extend([
                "### 数据时间范围\n",
                f"- 开始: {self.metadata.time_range_start.strftime('%Y-%m-%d %H:%M:%S')}",
                f"- 结束: {self.metadata.time_range_end.strftime('%Y-%m-%d %H:%M:%S')}",
                "",
            ])

        return "\n".join(summary_lines)

    def _get_severity_icon(self, severity: Severity) -> str:
        """获取严重程度图标"""
        icons = {
            Severity.HIGH: "🔴",
            Severity.MEDIUM: "🟡",
            Severity.LOW: "🟢",
        }
        return icons.get(severity, "⚪")

    def _get_severity_text(self, severity: Severity) -> str:
        """获取严重程度文本"""
        texts = {
            Severity.HIGH: "高危",
            Severity.MEDIUM: "中危",
            Severity.LOW: "低危",
        }
        return texts.get(severity, "未知")

    def _get_event_type_text(self, event_type: str) -> str:
        """获取事件类型中文名称"""
        type_map = {
            "ORDER": "医嘱",
            "BILL": "计费",
            "NURSING": "护理",
        }
        return type_map.get(event_type, event_type)

    def _get_breakpoint_type_text(self, bp_type: str) -> str:
        """获取断点类型中文名称"""
        type_map = {
            "TIME_GAP": "时间间隔异常",
            "SEQUENCE_CONTRADICTION": "顺序矛盾",
            "MISSING_BILL": "计费缺失",
            "MISSING_NURSING": "护理记录缺失",
            "DATA_GAP": "数据空白",
            "PRE_BILLING": "预记账异常",
            "PRE_BILLING_TIMEOUT": "预记账超时",
            "ORDER_BILL_GAP": "医嘱计费间隔异常",
            "NURSING_BEFORE_ORDER": "护理早于医嘱",
            "NURSING_DELAY": "护理执行延迟",
            "ORDER_NURSING_GAP": "医嘱护理间隔异常",
            "BILL_ORDER_CONTRADICTION": "计费医嘱顺序矛盾",
            "NURSING_ORDER_CONTRADICTION": "护理医嘱顺序矛盾",
            "DUPLICATE_EVENT": "重复事件",
        }
        return type_map.get(bp_type, bp_type)

    def generate_breakpoint_detail_list(self) -> str:
        """生成详细矛盾列表

        Returns:
            Markdown 格式的详细矛盾列表
        """
        if not self.breakpoints:
            return "## 🔍 详细矛盾列表\n\n**未检测到断点**\n"

        detail_lines = [
            "## 🔍 详细矛盾列表\n",
            f"共检测到 {len(self.breakpoints)} 个可疑断点\n",
        ]

        # 按严重程度分组
        high_bp = [bp for bp in self.breakpoints if bp.severity == Severity.HIGH]
        medium_bp = [bp for bp in self.breakpoints if bp.severity == Severity.MEDIUM]
        low_bp = [bp for bp in self.breakpoints if bp.severity == Severity.LOW]

        # 高危断点
        if high_bp:
            detail_lines.append("\n### 🔴 高危断点\n")
            for i, bp in enumerate(high_bp, 1):
                detail_lines.extend(self._format_breakpoint(bp, i, "HIGH"))

        # 中危断点
        if medium_bp:
            detail_lines.append("\n### 🟡 中危断点\n")
            for i, bp in enumerate(medium_bp, 1):
                detail_lines.extend(self._format_breakpoint(bp, i, "MEDIUM"))

        # 低危断点
        if low_bp:
            detail_lines.append("\n### 🟢 低危断点\n")
            for i, bp in enumerate(low_bp, 1):
                detail_lines.extend(self._format_breakpoint(bp, i, "LOW"))

        return "\n".join(detail_lines)

    def _format_breakpoint(self, bp: Breakpoint, index: int, severity: str) -> list[str]:
        """格式化单个断点为 Markdown 列表

        Args:
            bp: 断点对象
            index: 序号
            severity: 严重程度

        Returns:
            Markdown 格式化列表
        """
        lines = [
            f"**{index}. [{bp.breakpoint_id}] {self._get_breakpoint_type_text(bp.breakpoint_type)}**\n",
            f"- 患者ID: `{bp.patient_id}`\n",
            f"- 严重程度: {self._get_severity_icon(bp.severity)} {self._get_severity_text(bp.severity)}\n",
            f"- 问题描述: {bp.description}\n",
        ]

        # 添加关联事件
        if bp.related_events:
            lines.append("- 关联事件:\n")
            for evt in bp.related_events:
                evt_time = evt.event_time.strftime('%Y-%m-%d %H:%M:%S')
                evt_type = self._get_event_type_text(evt.event_type.value)
                lines.append(f"  - [{evt_type}] {evt.event_name} @ {evt_time}\n")

        # 添加整改建议
        if bp.suggestion:
            lines.append(f"- 💡 整改建议:\n")
            for line in bp.suggestion.strip().split('\n'):
                lines.append(f"  {line}\n")

        lines.append("---\n")
        return lines

    def generate_suggestions(self) -> str:
        """生成整改建议汇总

        Returns:
            Markdown 格式的整改建议
        """
        if not self.breakpoints:
            return "## 💡 整改建议\n\n**未检测到断点，无需整改。**\n"

        # 按类型分组断点
        bp_by_type: dict[str, list[Breakpoint]] = {}
        for bp in self.breakpoints:
            if bp.breakpoint_type not in bp_by_type:
                bp_by_type[bp.breakpoint_type] = []
            bp_by_type[bp.breakpoint_type].append(bp)

        suggestion_lines = [
            "## 💡 整改建议\n",
            f"针对检测到的 {len(self.breakpoints)} 个断点，建议按以下方向核查：\n",
        ]

        # 高危优先处理
        high_bp = [bp for bp in self.breakpoints if bp.severity == Severity.HIGH]
        if high_bp:
            suggestion_lines.append("\n### 🚨 高危问题（优先处理）\n")
            for bp in high_bp:
                bp_type_text = self._get_breakpoint_type_text(bp.breakpoint_type)
                suggestion_lines.append(f"**{bp.breakpoint_id} - {bp_type_text}**\n")
                suggestion_lines.append(f"患者 `{bp.patient_id}`: {bp.description}\n")
                if bp.suggestion:
                    for line in bp.suggestion.strip().split('\n'):
                        suggestion_lines.append(f"- {line}\n")
                suggestion_lines.append("\n")

        # 通用整改方向
        suggestion_lines.extend([
            "### 📋 通用核查方向\n",
            "1. **计费与医嘱一致性**: 核查预记账操作是否合规，医嘱执行与计费时间是否匹配\n",
            "2. **护理记录完整性**: 确认护理类医嘱（输液、注射、换药等）是否有对应护理记录\n",
            "3. **时间顺序合理性**: 检查各系统时间戳是否准确，跨系统事件顺序是否符合业务逻辑\n",
            "4. **数据接口稳定性**: 如发现数据空白或缺失，请联系信息科核查接口状态\n",
        ])

        return "\n".join(suggestion_lines)

    def generate_markdown_report(
        self,
        metadata: ReportMetadata,
        breakpoints: list[Breakpoint],
    ) -> str:
        """生成完整的 Markdown 报告

        Args:
            metadata: 报告元数据
            breakpoints: 断点列表

        Returns:
            完整的 Markdown 格式报告
        """
        self.metadata = metadata
        self.breakpoints = breakpoints

        report_parts = [
            "# 🏥 跨系统时间线可疑断点检测报告\n",
            "---\n",
            self.generate_breakpoint_summary(),
            "\n",
            self.generate_breakpoint_detail_list(),
            "\n",
            self.generate_suggestions(),
            "\n",
            "---\n",
            f"*报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n",
        ]

        return "\n".join(report_parts)

    def generate_patient_timeline_text(
        self,
        patient_id: str,
        events: list[TimelineEvent],
    ) -> str:
        """生成单个患者的时间线文本

        Args:
            patient_id: 患者ID
            events: 事件列表（已按时间排序）

        Returns:
            Markdown 格式的患者时间线
        """
        if not events:
            return f"**患者 {patient_id}**: 暂无事件数据\n"

        lines = [
            f"### 患者: `{patient_id}`\n",
            f"共 {len(events)} 条事件\n",
            "| 时间 | 类型 | 事件名称 |",
            "|------|------|----------|",
        ]

        for evt in events:
            evt_time = evt.event_time.strftime('%Y-%m-%d %H:%M:%S')
            evt_type = self._get_event_type_text(evt.event_type.value)
            lines.append(f"| {evt_time} | {evt_type} | {evt.event_name} |")

        lines.append("")
        return "\n".join(lines)

    def generate_summary_table(self) -> str:
        """生成断点汇总表

        Returns:
            Markdown 格式的汇总表
        """
        if not self.breakpoints:
            return "## 📋 断点汇总表\n\n**未检测到断点**\n"

        table_lines = [
            "## 📋 断点汇总表\n",
            "| 序号 | 断点ID | 患者ID | 类型 | 严重程度 | 描述摘要 |",
            "|------|--------|--------|------|----------|----------|",
        ]

        for i, bp in enumerate(self.breakpoints, 1):
            bp_type_text = self._get_breakpoint_type_text(bp.breakpoint_type)
            severity_text = self._get_severity_text(bp.severity)
            # 截取描述前50字符
            desc_preview = bp.description[:50] + "..." if len(bp.description) > 50 else bp.description
            table_lines.append(
                f"| {i} | {bp.breakpoint_id} | `{bp.patient_id}` | "
                f"{bp_type_text} | {self._get_severity_icon(bp.severity)} {severity_text} | "
                f"{desc_preview} |"
            )

        table_lines.append("")
        return "\n".join(table_lines)
