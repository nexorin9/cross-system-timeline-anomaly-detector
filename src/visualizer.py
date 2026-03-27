"""ECharts 可视化模块 - HTML 时间线可视化生成"""
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.models import TimelineEvent, Breakpoint, EventType, Severity
from src.aligner import AlignedPatientTimeline


# 事件类型颜色配置
EVENT_TYPE_COLORS = {
    EventType.ORDER: "#5470C6",    # 蓝色 - 医嘱
    EventType.BILL: "#91CC75",     # 绿色 - 计费
    EventType.NURSING: "#EE6666",  # 红色 - 护理
}

# 事件类型中文名称
EVENT_TYPE_NAMES = {
    EventType.ORDER: "医嘱",
    EventType.BILL: "计费",
    EventType.NURSING: "护理",
}

# 严重程度颜色
SEVERITY_COLORS = {
    Severity.HIGH: "#FF0000",
    Severity.MEDIUM: "#FFA500",
    Severity.LOW: "#FFFF00",
}

# 严重程度中文名称
SEVERITY_NAMES = {
    Severity.HIGH: "高危",
    Severity.MEDIUM: "中危",
    Severity.LOW: "低危",
}


@dataclass
class VisualizationConfig:
    """可视化配置"""
    title: str = "跨系统时间线可疑断点检测报告"
    page_size: int = 5  # 每页显示的患者数
    timeline_height: int = 120  # 每个患者时间线的高度
    show_bill_lines: bool = True  # 是否显示医嘱-计费连接线
    show_nursing_lines: bool = True  # 是否显示医嘱-护理连接线
    time_gap_threshold: float = 3600  # 时间间隔阈值（秒），超过则显示断点标记


class TimelineVisualizer:
    """基于 ECharts 的时间线可视化器

    生成交互式 HTML 时间线报告，支持：
    - 多患者时间线并排展示
    - 事件类型颜色区分
    - 断点高亮标记
    - 悬停提示
    - 缩放和平移
    - 多患者分页
    """

    def __init__(self, config: Optional[VisualizationConfig] = None):
        """初始化可视化器

        Args:
            config: 可视化配置
        """
        self.config = config or VisualizationConfig()

    def _format_datetime(self, dt: datetime) -> str:
        """格式化日期时间用于 ECharts"""
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    def _get_event_color(self, event_type: EventType) -> str:
        """获取事件类型对应的颜色"""
        return EVENT_TYPE_COLORS.get(event_type, "#999999")

    def _get_severity_color(self, severity: Severity) -> str:
        """获取严重程度对应的颜色"""
        return SEVERITY_COLORS.get(severity, "#999999")

    def _get_event_type_name(self, event_type: EventType) -> str:
        """获取事件类型中文名称"""
        return EVENT_TYPE_NAMES.get(event_type, "未知")

    def _get_severity_name(self, severity: Severity) -> str:
        """获取严重程度中文名称"""
        return SEVERITY_NAMES.get(severity, "未知")

    def _build_breakpoint_markers(
        self,
        breakpoints: list[Breakpoint],
        min_time: datetime,
    ) -> list[dict]:
        """构建断点标记数据

        Args:
            breakpoints: 断点列表
            min_time: 时间线起始时间（用于计算标记位置）

        Returns:
            ECharts 标记点数据列表
        """
        markers = []
        for bp in breakpoints:
            if not bp.related_events:
                continue

            # 使用第一个关联事件的时间作为断点位置
            event = bp.related_events[0]
            x_position = (event.event_time - min_time).total_seconds() * 1000  # 转换为毫秒

            markers.append({
                "patient_id": bp.patient_id,
                "breakpoint_id": bp.breakpoint_id,
                "x": x_position,
                "time": self._format_datetime(event.event_time),
                "severity": bp.severity.value,
                "severity_name": self._get_severity_name(bp.severity),
                "severity_color": self._get_severity_color(bp.severity),
                "type": bp.breakpoint_type,
                "description": bp.description,
                "suggestion": bp.suggestion,
                "events": [
                    {
                        "name": e.event_name,
                        "type": e.event_type.value,
                        "type_name": self._get_event_type_name(e.event_type),
                        "time": self._format_datetime(e.event_time),
                    }
                    for e in bp.related_events
                ],
            })
        return markers

    def _build_timeline_data(
        self,
        timeline: AlignedPatientTimeline,
        breakpoints: list[Breakpoint],
        min_time: datetime,
        max_time: datetime,
    ) -> dict:
        """构建单个患者的时间线数据

        Args:
            timeline: 对齐后的患者时间线
            breakpoints: 该患者的断点列表
            min_time: 全局最小时间
            max_time: 全局最大时间

        Returns:
            时间线数据字典
        """
        sorted_events = timeline.get_all_sorted()

        # 构建事件数据
        order_data = []
        bill_data = []
        nursing_data = []

        for evt in sorted_events:
            x_position = (evt.event_time - min_time).total_seconds() * 1000
            event_info = {
                "x": x_position,
                "time": self._format_datetime(evt.event_time),
                "name": evt.event_name,
                "type": evt.event_type.value,
                "type_name": self._get_event_type_name(evt.event_type),
                "event_id": evt.event_id,
            }

            if evt.event_type == EventType.ORDER:
                order_data.append(event_info)
            elif evt.event_type == EventType.BILL:
                bill_data.append(event_info)
            elif evt.event_type == EventType.NURSING:
                nursing_data.append(event_info)

        # 构建断点标记
        bp_markers = self._build_breakpoint_markers(breakpoints, min_time)

        return {
            "patient_id": timeline.patient_id,
            "events": {
                "order": order_data,
                "bill": bill_data,
                "nursing": nursing_data,
            },
            "breakpoints": bp_markers,
            "event_count": len(sorted_events),
            "breakpoint_count": len(breakpoints),
        }

    def _build_patient_timelines(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        breakpoints: dict[str, list[Breakpoint]],
    ) -> tuple[list[dict], datetime, datetime]:
        """构建所有患者的时间线数据

        Returns:
            (时间线数据列表, 最小时间, 最大时间)
        """
        # 计算全局时间范围
        all_times = []
        for timeline in timelines.values():
            for event in timeline.events:
                all_times.append(event.event_time)

        if not all_times:
            return [], datetime.now(), datetime.now()

        min_time = min(all_times)
        max_time = max(all_times)

        # 为每个患者构建时间线
        timeline_data_list = []
        for patient_id, timeline in timelines.items():
            patient_breakpoints = breakpoints.get(patient_id, [])
            data = self._build_timeline_data(
                timeline, patient_breakpoints, min_time, max_time
            )
            timeline_data_list.append(data)

        # 按患者ID排序
        timeline_data_list.sort(key=lambda x: x["patient_id"])

        return timeline_data_list, min_time, max_time

    def _generate_echarts_config(
        self,
        timeline_data_list: list[dict],
        min_time: datetime,
        max_time: datetime,
        page: int = 0,
    ) -> dict:
        """生成 ECharts 配置

        Args:
            timeline_data_list: 所有患者时间线数据
            min_time: 最小时间
            max_time: 最大时间
            page: 当前页码

        Returns:
            ECharts 配置字典
        """
        page_size = self.config.page_size
        start_idx = page * page_size
        end_idx = min(start_idx + page_size, len(timeline_data_list))
        page_data = timeline_data_list[start_idx:end_idx]
        total_pages = (len(timeline_data_list) + page_size - 1) // page_size

        # 计算时间范围（毫秒）
        time_range_ms = (max_time - min_time).total_seconds() * 1000

        # 构建 series 数据
        series = []
        y_axis_data = []

        for i, patient_data in enumerate(page_data):
            patient_id = patient_data["patient_id"]
            y_base = (i + 1) * self.config.timeline_height

            # 医嘱事件
            order_events = patient_data["events"]["order"]
            if order_events:
                series.append({
                    "name": f"{patient_id}-医嘱",
                    "type": "scatter",
                    "yAxisIndex": i,
                    "xAxisIndex": 0,
                    "symbol": "circle",
                    "symbolSize": 12,
                    "itemStyle": {"color": EVENT_TYPE_COLORS[EventType.ORDER]},
                    "data": [[e["x"], y_base] for e in order_events],
                })

            # 计费事件
            bill_events = patient_data["events"]["bill"]
            if bill_events:
                series.append({
                    "name": f"{patient_id}-计费",
                    "type": "scatter",
                    "yAxisIndex": i,
                    "xAxisIndex": 0,
                    "symbol": "rect",
                    "symbolSize": 10,
                    "itemStyle": {"color": EVENT_TYPE_COLORS[EventType.BILL]},
                    "data": [[e["x"], y_base] for e in bill_events],
                })

            # 护理事件
            nursing_events = patient_data["events"]["nursing"]
            if nursing_events:
                series.append({
                    "name": f"{patient_id}-护理",
                    "type": "scatter",
                    "yAxisIndex": i,
                    "xAxisIndex": 0,
                    "symbol": "diamond",
                    "symbolSize": 10,
                    "itemStyle": {"color": EVENT_TYPE_COLORS[EventType.NURSING]},
                    "data": [[e["x"], y_base] for e in nursing_events],
                })

            # 断点标记
            for bp in patient_data["breakpoints"]:
                series.append({
                    "name": f"{patient_id}-断点-{bp['breakpoint_id']}",
                    "type": "scatter",
                    "yAxisIndex": i,
                    "xAxisIndex": 0,
                    "symbol": "pin",
                    "symbolSize": 20,
                    "itemStyle": {"color": bp["severity_color"], "borderColor": "#000", "borderWidth": 2},
                    "data": [[bp["x"], y_base]],
                    "z": 100,
                })

            # 添加连接线（显示时间线基线）
            series.append({
                "name": f"{patient_id}-时间线",
                "type": "line",
                "yAxisIndex": i,
                "xAxisIndex": 0,
                "symbol": "none",
                "lineStyle": {"color": "#ccc", "type": "dashed", "width": 1},
                "data": [[0, y_base], [time_range_ms, y_base]],
                "tooltip": {"show": False},
            })

            y_axis_data.append(f"患者: {patient_id} ({patient_data['event_count']}事件, {patient_data['breakpoint_count']}断点)")

        # Y 轴配置（每个患者一行）
        y_axes = []
        for i, label in enumerate(y_axis_data):
            y_axes.append({
                "type": "value",
                "position": "left",
                "axisLine": {"show": True, "lineStyle": {"color": "#999"}},
                "axisLabel": {"show": True, "textStyle": {"fontSize": 11}, "formatter": label},  # 标签由JS处理
                "show": i == 0,
                "axisTick": {"show": False},
                "splitLine": {"show": False},
            })

        # X 轴配置（时间轴）
        x_axis = {
            "type": "time",
            "position": "bottom",
            "min": 0,
            "max": time_range_ms,
            "axisLabel": {
                "formatter": "{MM}-{dd} {HH}:{mm}"  # ECharts 内置时间格式化
            },
            "axisLine": {"onZero": False},
            "splitLine": {"show": True, "lineStyle": {"type": "dashed", "color": "#eee"}},
        }

        config = {
            "title": {
                "text": f"{self.config.title} (第 {page + 1}/{total_pages} 页)",
                "subtext": f"共 {len(timeline_data_list)} 位患者 | 时间范围: {self._format_datetime(min_time)} ~ {self._format_datetime(max_time)}",
                "left": "center",
            },
            "legend": {
                "data": ["医嘱", "计费", "护理", "断点"],
                "top": 60,
                "left": "center",
            },
            "tooltip": {
                "trigger": "item",
                "backgroundColor": "rgba(50, 50, 50, 0.9)",
                "borderColor": "#333",
                "textStyle": {"color": "#fff"},
            },
            "grid": {
                "left": "15%",
                "right": "5%",
                "top": 110,
                "bottom": "15%",
                "containLabel": False,
            },
            "xAxis": x_axis,
            "yAxis": y_axes,
            "series": series,
            "dataZoom": [
                {
                    "type": "slider",
                    "xAxisIndex": 0,
                    "filterMode": "none",
                    "bottom": 5,
                    "height": 20,
                },
                {
                    "type": "inside",
                    "xAxisIndex": 0,
                    "filterMode": "none",
                },
            ],
            "pageInfo": {
                "current_page": page + 1,
                "total_pages": total_pages,
                "total_patients": len(timeline_data_list),
                "page_size": page_size,
            },
        }

        return config

    def _make_tooltip(self, patient_id: str, event_type: str, event: dict) -> str:
        """生成事件提示内容"""
        return (
            f"<div style='font-weight:bold'>{patient_id} - {event_type}</div>"
            f"<div>事件: {event['name']}</div>"
            f"<div>时间: {event['time']}</div>"
            f"<div>类型: {event['type_name']}</div>"
        )

    def _make_breakpoint_tooltip(self, bp: dict) -> str:
        """生成断点提示内容"""
        events_html = "<br>".join([
            f"- {e['type_name']}: {e['name']} ({e['time']})"
            for e in bp["events"]
        ])
        return (
            f"<div style='font-weight:bold;color:{bp['severity_color']}'>"
            f"🚨 断点: {bp['breakpoint_id']} ({bp['severity_name']})</div>"
            f"<div style='font-size:11px'>{bp['description'][:50]}...</div>"
            f"<div style='margin-top:5px'><b>关联事件:</b><br>{events_html}</div>"
            f"<div style='margin-top:5px'><b>建议:</b> {bp.get('suggestion', '无')[:50]}...</div>"
        )

    def generate_html(
        self,
        timelines: dict[str, AlignedPatientTimeline],
        breakpoints: dict[str, list[Breakpoint]],
        output_path: str,
    ) -> str:
        """生成完整的 HTML 可视化报告

        Args:
            timelines: 所有患者的对齐时间线
            breakpoints: 所有患者的断点列表
            output_path: 输出 HTML 文件路径

        Returns:
            生成的 HTML 文件路径
        """
        # 构建时间线数据
        timeline_data_list, min_time, max_time = self._build_patient_timelines(
            timelines, breakpoints
        )

        if not timeline_data_list:
            # 无数据时生成空报告
            timeline_data_list = []
            min_time = datetime.now()
            max_time = datetime.now()

        # 生成 ECharts 配置
        echarts_config = self._generate_echarts_config(
            timeline_data_list, min_time, max_time, page=0
        )

        # 生成完整 HTML
        html_content = self._generate_html_page(echarts_config, timeline_data_list)

        # 写入文件
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        return str(output_file)

    def _get_jinja_env(self) -> Environment:
        """获取 Jinja2 环境"""
        template_dir = Path(__file__).parent.parent / "templates"
        env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        return env

    def _generate_html_page(
        self,
        echarts_config: dict,
        timeline_data_list: list[dict],
    ) -> str:
        """生成完整的 HTML 页面（使用 Jinja2 模板）

        Args:
            echarts_config: ECharts 配置
            timeline_data_list: 时间线数据列表

        Returns:
            HTML 字符串
        """
        env = self._get_jinja_env()
        template = env.get_template("report.html")

        # 准备模板变量
        config_json = json.dumps(echarts_config, ensure_ascii=False)
        data_json = json.dumps(timeline_data_list, ensure_ascii=False, default=str)

        # 渲染模板
        html_content = template.render(
            title=self.config.title,
            timeline_data_json=data_json,
            echarts_config_json=config_json,
            generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            timeline_height=self.config.timeline_height,
            page_size=self.config.page_size,
            show_breakpoint_details=False,  # 可根据配置开启
        )

        return html_content

    def generate_patient_html(
        self,
        patient_id: str,
        timeline: AlignedPatientTimeline,
        breakpoints: list[Breakpoint],
        output_path: str,
    ) -> str:
        """为单个患者生成独立的 HTML 可视化报告

        Args:
            patient_id: 患者ID
            timeline: 对齐后的患者时间线
            breakpoints: 该患者的断点列表
            output_path: 输出 HTML 文件路径

        Returns:
            生成的 HTML 文件路径
        """
        sorted_events = timeline.get_all_sorted()

        if not sorted_events:
            return ""

        min_time = min(e.event_time for e in sorted_events)
        max_time = max(e.event_time for e in sorted_events)
        time_range_ms = (max_time - min_time).total_seconds() * 1000

        # 构建事件数据
        events_for_chart = []
        for evt in sorted_events:
            x_pos = (evt.event_time - min_time).total_seconds() * 1000
            events_for_chart.append({
                "x": x_pos,
                "time": self._format_datetime(evt.event_time),
                "name": evt.event_name,
                "type": evt.event_type.value,
                "type_name": self._get_event_type_name(evt.event_type),
                "color": self._get_event_color(evt.event_type),
            })

        # 构建断点数据
        bp_markers = []
        for bp in breakpoints:
            if bp.related_events:
                event = bp.related_events[0]
                x_pos = (event.event_time - min_time).total_seconds() * 1000
                bp_markers.append({
                    "x": x_pos,
                    "bp_id": bp.breakpoint_id,
                    "severity": bp.severity.value,
                    "severity_name": self._get_severity_name(bp.severity),
                    "severity_color": self._get_severity_color(bp.severity),
                    "description": bp.description,
                    "suggestion": bp.suggestion,
                })

        events_json = json.dumps(events_for_chart, ensure_ascii=False)
        bp_json = json.dumps(bp_markers, ensure_ascii=False)

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>患者 {patient_id} 时间线详情</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Microsoft YaHei", sans-serif;
            background-color: #f5f5f5;
            padding: 20px;
        }}
        .header {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header h1 {{
            font-size: 20px;
            color: #1a1a2e;
        }}
        .info {{
            display: flex;
            gap: 20px;
            margin-top: 10px;
            font-size: 14px;
            color: #666;
        }}
        .chart-container {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        #chart {{
            width: 100%;
            height: 400px;
        }}
        .legend {{
            display: flex;
            gap: 20px;
            margin-top: 15px;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 5px;
            font-size: 13px;
        }}
        .dot {{ width: 10px; height: 10px; border-radius: 50%; }}
        .rect {{ width: 10px; height: 10px; border-radius: 2px; }}
        .diamond {{ width: 8px; height: 8px; transform: rotate(45deg); }}
    </style>
</head>
<body>
    <div class="header">
        <h1>患者: {patient_id}</h1>
        <div class="info">
            <span>📊 共 {len(sorted_events)} 条事件</span>
            <span>🚨 {len(breakpoints)} 个断点</span>
            <span>⏰ 时间范围: {self._format_datetime(min_time)} ~ {self._format_datetime(max_time)}</span>
        </div>
    </div>

    <div class="chart-container">
        <div id="chart"></div>
        <div class="legend">
            <div class="legend-item"><div class="dot" style="background:#5470C6"></div> 医嘱</div>
            <div class="legend-item"><div class="rect" style="background:#91CC75"></div> 计费</div>
            <div class="legend-item"><div class="diamond" style="background:#EE6666"></div> 护理</div>
        </div>
    </div>

    <script>
        const eventsData = {events_json};
        const bpData = {bp_json};
        const timeRangeMs = {time_range_ms};

        const series = [];

        // 添加事件散点
        eventsData.forEach(e => {{
            series.push({{
                type: 'scatter',
                symbol: e.type === 'ORDER' ? 'circle' : (e.type === 'BILL' ? 'rect' : 'diamond'),
                symbolSize: 12,
                itemStyle: {{ color: e.color }},
                data: [[e.x, 50]],
                tooltip: {{
                    formatter: `<b>${{e.type_name}}</b><br/>事件: ${{e.name}}<br/>时间: ${{e.time}}`
                }}
            }});
        }});

        // 添加断点标记
        bpData.forEach(bp => {{
            series.push({{
                type: 'scatter',
                symbol: 'pin',
                symbolSize: 25,
                itemStyle: {{ color: bp.severity_color, borderColor: '#000', borderWidth: 2 }},
                data: [[bp.x, 50]],
                tooltip: {{
                    formatter: `<div style='color:${{bp.severity_color}}'><b>🚨 ${{bp.bp_id}} (${{bp.severity_name}})</b></div>
                               <div style='font-size:11px'>${{bp.description}}</div>`
                }},
                z: 100
            }});
        }});

        // 添加时间线
        series.push({{
            type: 'line',
            symbol: 'none',
            lineStyle: {{ color: '#ddd', type: 'dashed' }},
            data: [[0, 50], [timeRangeMs, 50]],
            tooltip: {{ show: false }}
        }});

        const chart = echarts.init(document.getElementById('chart'));
        chart.setOption({{
            title: {{
                text: '时间线详情',
                left: 'center'
            }},
            tooltip: {{ trigger: 'item' }},
            xAxis: {{
                type: 'time',
                min: 0,
                max: timeRangeMs,
                axisLabel: {{
                    formatter: v => new Date(v).toLocaleString('zh-CN', {{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}})
                }}
            }},
            yAxis: {{
                type: 'value',
                show: false
            }},
            series: series,
            dataZoom: [{{ type: 'slider', xAxisIndex: 0 }}],
        }});

        window.addEventListener('resize', () => chart.resize());
    </script>
</body>
</html>"""

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        return str(output_file)
