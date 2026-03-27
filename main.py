#!/usr/bin/env python3
"""Cross-System Timeline Anomaly Detector - 主 CLI 入口

跨系统时间线可疑断点检测器
对齐医嘱、计费、护理记录时间线，自动标出可疑断点，生成时序矛盾报告和HTML可视化时间线。

用法:
    python main.py --orders data/sample_orders.csv --bills data/sample_bills.csv --nursing data/sample_nursing.csv
    python main.py --orders orders.csv --bills bills.csv --output report.html --format html
"""
import argparse
import sys
from pathlib import Path
from datetime import datetime

from src.loaders import load_all
from src.aligner import TimelineAligner
from src.detector import BreakpointDetector
from src.rules import create_default_rule_engine
from src.reporter import ReportGenerator, ReportMetadata
from src.visualizer import TimelineVisualizer, VisualizationConfig
from src.models import Severity


def parse_arguments():
    """解析命令行参数

    Returns:
        argparse.Namespace: 解析后的参数
    """
    parser = argparse.ArgumentParser(
        description="跨系统时间线可疑断点检测器 - 对齐医嘱、计费、护理记录时间线，自动标出可疑断点",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s --orders orders.csv --bills bills.csv --nursing nursing.csv
  %(prog)s --orders orders.csv --bills bills.csv --output report.html --format html
  %(prog)s --orders orders.csv --bills bills.csv --format markdown -v
        """
    )

    parser.add_argument(
        "--orders", "-o",
        type=str,
        help="医嘱 CSV 文件路径"
    )

    parser.add_argument(
        "--bills", "-b",
        type=str,
        help="计费 CSV 文件路径"
    )

    parser.add_argument(
        "--nursing", "-n",
        type=str,
        help="护理记录 CSV 文件路径"
    )

    parser.add_argument(
        "--output", "-out",
        type=str,
        default="output/report",
        help="输出文件路径（不含扩展名，默认: output/report）"
    )

    parser.add_argument(
        "--format", "-f",
        type=str,
        choices=["html", "markdown", "both"],
        default="html",
        help="输出格式: html, markdown, both（默认: html）"
    )

    parser.add_argument(
        "--date-format",
        type=str,
        default="%Y-%m-%d %H:%M:%S",
        help="日期时间格式（默认: %%Y-%%m-%%d %%H:%%M:%%S）"
    )

    parser.add_argument(
        "--encoding",
        type=str,
        default="utf-8-sig",
        help="文件编码（默认: utf-8-sig）"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="count",
        default=0,
        help="详细输出（可叠加：-v, -vv）"
    )

    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="静默模式，只输出关键信息"
    )

    parser.add_argument(
        "--filter",
        type=str,
        metavar="PATIENT_ID",
        action="append",
        help="按患者ID筛选（可多次使用筛选多个患者）"
    )

    parser.add_argument(
        "--min-severity",
        type=str,
        choices=["HIGH", "MEDIUM", "LOW"],
        help="只显示指定严重程度及以上的断点（HIGH > MEDIUM > LOW）"
    )

    parser.add_argument(
        "--only-critical",
        action="store_true",
        help="只显示高危断点（等同于 --min-severity HIGH）"
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0"
    )

    return parser.parse_args()


def validate_file_path(file_path: str, arg_name: str) -> Path:
    """验证文件路径是否有效

    Args:
        file_path: 文件路径字符串
        arg_name: 参数名称（用于错误提示）

    Returns:
        Path: 验证后的 Path 对象

    Raises:
        FileNotFoundError: 文件不存在
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"{arg_name} 指定的文件不存在: {file_path}")
    if not path.is_file():
        raise FileNotFoundError(f"{arg_name} 指定的不是文件: {file_path}")
    return path


def validate_input_files(args):
    """验证所有输入文件

    Args:
        args: 命令行参数

    Returns:
        dict: 验证后的文件路径字典
    """
    files = {}

    if args.orders:
        files["orders"] = validate_file_path(args.orders, "--orders")
    if args.bills:
        files["bills"] = validate_file_path(args.bills, "--bills")
    if args.nursing:
        files["nursing"] = validate_file_path(args.nursing, "--nursing")

    if not files:
        raise ValueError("必须至少指定一个输入文件（--orders, --bills, 或 --nursing）")

    return files


def print_progress(message: str, verbose_level: int = 1, quiet: bool = False):
    """打印进度信息

    Args:
        message: 进度消息
        verbose_level: 需要的详细级别（0=总是, 1=普通, 2=详细）
        quiet: 是否静默模式
    """
    if quiet:
        return
    if verbose_level <= 2:  # 默认 verbose 级别
        print(message)


def print_step(step: int, total: int, message: str, verbose: int = 1):
    """打印步骤进度

    Args:
        step: 当前步骤
        total: 总步骤数
        message: 步骤消息
        verbose: 详细级别
    """
    if verbose >= 1:
        print(f"[{step}/{total}] {message}")


def main():
    """主函数"""
    # 解析参数
    args = parse_arguments()

    verbose = args.verbose
    quiet = args.quiet

    if not quiet:
        print("=" * 60)
        print("跨系统时间线可疑断点检测器")
        print("Cross-System Timeline Anomaly Detector v0.1.0")
        print("=" * 60)

    # ========== 步骤 1: 验证输入文件 ==========
    print_step(1, 5, "验证输入文件...", verbose)
    try:
        input_files = validate_input_files(args)
    except (FileNotFoundError, ValueError) as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)

    if verbose >= 1:
        for file_type, path in input_files.items():
            print(f"  - {file_type}: {path}")

    # ========== 步骤 2: 加载数据 ==========
    print_step(2, 5, "加载 CSV 数据...", verbose)

    try:
        events = load_all(
            orders_path=str(input_files.get("orders")) if "orders" in input_files else None,
            bills_path=str(input_files.get("bills")) if "bills" in input_files else None,
            nursing_path=str(input_files.get("nursing")) if "nursing" in input_files else None,
            date_format=args.date_format,
            encoding=args.encoding,
        )
    except Exception as e:
        print(f"错误: 数据加载失败: {e}", file=sys.stderr)
        sys.exit(1)

    if not events:
        print("警告: 未加载到任何事件数据", file=sys.stderr)
        sys.exit(1)

    print_progress(f"  成功加载 {len(events)} 个事件", verbose, quiet)

    # ========== 步骤 3: 时间线对齐 ==========
    print_step(3, 5, "执行时间线对齐...", verbose)

    aligner = TimelineAligner()
    timelines = aligner.align(events)
    patient_ids = aligner.get_patient_ids(timelines)

    print_progress(f"  对齐了 {len(patient_ids)} 位患者的时间线", verbose, quiet)

    # ========== 应用患者ID筛选 ==========
    if args.filter:
        filter_ids = set(args.filter)
        filtered_timelines = {pid: tl for pid, tl in timelines.items() if pid in filter_ids}
        filtered_count = len(timelines) - len(filtered_timelines)
        timelines = filtered_timelines
        patient_ids = aligner.get_patient_ids(timelines)
        if not quiet and verbose >= 1:
            print(f"  患者筛选: 排除了 {filtered_count} 位患者，保留 {len(patient_ids)} 位")
        if not patient_ids:
            print("错误: 筛选后没有患者数据", file=sys.stderr)
            sys.exit(1)

    # ========== 步骤 4: 断点检测 ==========
    print_step(4, 5, "执行断点检测...", verbose)

    # 使用规则引擎 + 检测器
    rule_engine = create_default_rule_engine()
    detector = BreakpointDetector()

    all_breakpoints = {}

    for patient_id in patient_ids:
        timeline = timelines[patient_id]

        # 规则引擎检测
        rule_results = rule_engine.detect_all(timeline.get_all_sorted())

        # 检测器检测
        breakpoints = detector.detect(timeline)

        # 合并断点
        for bp in breakpoints:
            if patient_id not in all_breakpoints:
                all_breakpoints[patient_id] = []
            all_breakpoints[patient_id].append(bp)

    total_breakpoints = sum(len(bps) for bps in all_breakpoints.values())
    print_progress(f"  检测到 {total_breakpoints} 个可疑断点", verbose, quiet)

    # ========== 应用严重程度筛选 ==========
    if args.only_critical or args.min_severity:
        # 确定最低严重程度阈值
        if args.only_critical:
            min_severity = Severity.HIGH
        else:
            min_severity = Severity[args.min_severity]

        # 严重程度排序（HIGH > MEDIUM > LOW）
        severity_order = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}
        min_severity_level = severity_order[min_severity]

        # 筛选断点
        filtered_breakpoints = {}
        filtered_total = 0
        for patient_id, bps in all_breakpoints.items():
            filtered_bps = [bp for bp in bps if severity_order.get(bp.severity, 99) <= min_severity_level]
            if filtered_bps:
                filtered_breakpoints[patient_id] = filtered_bps
                filtered_total += len(filtered_bps)

        filtered_count = total_breakpoints - filtered_total
        all_breakpoints = filtered_breakpoints
        total_breakpoints = filtered_total

        if not quiet and verbose >= 1:
            severity_name = min_severity.value
            print(f"  严重程度筛选: 排除了 {filtered_count} 个断点，保留 {total_breakpoints} 个（最低: {severity_name}）")

    # ========== 步骤 5: 生成报告 ==========
    print_step(5, 5, "生成报告...", verbose)

    # 准备输出目录
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 收集所有事件并生成元数据
    all_events_flat = []
    for timeline in timelines.values():
        all_events_flat.extend(timeline.events)

    # 统计筛选后的事件总数（用于报告准确性）
    filtered_event_count = len(all_events_flat)

    time_range_start = min(e.event_time for e in all_events_flat) if all_events_flat else None
    time_range_end = max(e.event_time for e in all_events_flat) if all_events_flat else None

    high_count = sum(1 for bps in all_breakpoints.values() for bp in bps if bp.severity.value == "HIGH")
    medium_count = sum(1 for bps in all_breakpoints.values() for bp in bps if bp.severity.value == "MEDIUM")
    low_count = sum(1 for bps in all_breakpoints.values() for bp in bps if bp.severity.value == "LOW")

    metadata = ReportMetadata(
        generated_at=datetime.now(),
        total_patients=len(patient_ids),
        total_events=filtered_event_count,
        total_breakpoints=total_breakpoints,
        high_severity_count=high_count,
        medium_severity_count=medium_count,
        low_severity_count=low_count,
        time_range_start=time_range_start,
        time_range_end=time_range_end,
    )

    # 收集所有断点用于报告
    all_breakpoints_list = []
    for bps in all_breakpoints.values():
        all_breakpoints_list.extend(bps)

    # 生成报告
    reporter = ReportGenerator()

    if args.format in ["markdown", "both"]:
        md_output = output_path.with_suffix(".md")
        markdown_report = reporter.generate_markdown_report(metadata, all_breakpoints_list)
        with open(md_output, "w", encoding="utf-8") as f:
            f.write(markdown_report)
        print_progress(f"  Markdown 报告已生成: {md_output}", verbose, quiet)

    if args.format in ["html", "both"]:
        html_output = output_path.with_suffix(".html")

        # 使用可视化器生成 HTML
        viz_config = VisualizationConfig(
            title="跨系统时间线可疑断点检测报告",
            page_size=5,
        )
        visualizer = TimelineVisualizer(viz_config)
        visualizer.generate_html(timelines, all_breakpoints, str(html_output))

        print_progress(f"  HTML 报告已生成: {html_output}", verbose, quiet)

    # ========== 完成 ==========
    if not quiet:
        print("=" * 60)
        print("检测完成!")
        print(f"  患者数: {len(patient_ids)}")
        print(f"  事件总数: {len(events)}")
        print(f"  检出断点: {total_breakpoints}")
        print(f"    - 高危: {high_count}")
        print(f"    - 中危: {medium_count}")
        print(f"    - 低危: {low_count}")
        print("=" * 60)

        if args.format in ["html", "both"]:
            print(f"HTML 报告: {html_output}")
        if args.format in ["markdown", "both"]:
            print(f"Markdown 报告: {md_output}")


if __name__ == "__main__":
    main()
