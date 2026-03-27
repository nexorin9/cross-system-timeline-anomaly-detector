"""默认配置：时间窗口、阈值等"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class TimeWindowConfig:
    """时间窗口配置"""
    order_bill_gap_max: int = 3600  # 医嘱与计费最大间隔（秒）
    order_nursing_gap_max: int = 7200  # 医嘱与护理最大间隔（秒）
    bill_nursing_gap_max: int = 3600  # 计费与护理最大间隔（秒）


@dataclass
class BreakpointConfig:
    """断点检测配置"""
    severity_threshold_high: float = 0.8  # 高危阈值
    severity_threshold_medium: float = 0.5  # 中危阈值
    time_gap_threshold: int = 1800  # 时间间隔异常阈值（秒）
    min_events_for_detection: int = 3  # 最少事件数


@dataclass
class OutputConfig:
    """输出配置"""
    output_dir: str = "output"
    report_format: str = "html"  # html, markdown
    include_suggestions: bool = True
    visualizer_theme: str = "default"


@dataclass
class DataConfig:
    """数据配置"""
    date_format: str = "%Y-%m-%d %H:%M:%S"
    encoding: str = "utf-8-sig"
    patient_id_column: str = "patient_id"
    time_column: str = "time"


@dataclass
class Config:
    """主配置类"""
    time_window: TimeWindowConfig = None
    breakpoint: BreakpointConfig = None
    output: OutputConfig = None
    data: DataConfig = None

    def __post_init__(self):
        if self.time_window is None:
            self.time_window = TimeWindowConfig()
        if self.breakpoint is None:
            self.breakpoint = BreakpointConfig()
        if self.output is None:
            self.output = OutputConfig()
        if self.data is None:
            self.data = DataConfig()


# 默认配置实例
DEFAULT_CONFIG = Config()


def get_default_config() -> Config:
    """获取默认配置"""
    return DEFAULT_CONFIG


def update_config_from_dict(config: Config, config_dict: dict) -> Config:
    """从字典更新配置"""
    if "time_window" in config_dict:
        for key, value in config_dict["time_window"].items():
            if hasattr(config.time_window, key):
                setattr(config.time_window, key, value)
    if "breakpoint" in config_dict:
        for key, value in config_dict["breakpoint"].items():
            if hasattr(config.breakpoint, key):
                setattr(config.breakpoint, key, value)
    if "output" in config_dict:
        for key, value in config_dict["output"].items():
            if hasattr(config.output, key):
                setattr(config.output, key, value)
    if "data" in config_dict:
        for key, value in config_dict["data"].items():
            if hasattr(config.data, key):
                setattr(config.data, key, value)
    return config
