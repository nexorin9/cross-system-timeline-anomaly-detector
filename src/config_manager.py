"""配置管理器 - YAML 配置读取、命令行覆盖、默认配置生成、配置验证"""
import os
import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Any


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
class DetectionThresholdsConfig:
    """检测阈值配置（与 detector.py 中 DetectionThresholds 对应）"""
    gap_threshold_order_bill: int = 7200  # 医嘱到计费超过2小时为异常
    gap_threshold_order_nursing: int = 14400  # 医嘱到护理超过4小时为异常
    gap_threshold_bill_nursing: int = 7200  # 计费到护理超过2小时为异常
    same_type_max_gap: int = 86400  # 连续同类型事件最大间隔（秒）
    order_contradiction_tolerance: int = 60  # 事件顺序矛盾容差（秒）
    score_high: int = 70  # 高危分阈值
    score_medium: int = 40  # 中危分阈值


@dataclass
class AppConfig:
    """主配置类"""
    time_window: TimeWindowConfig = field(default_factory=TimeWindowConfig)
    breakpoint: BreakpointConfig = field(default_factory=BreakpointConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    data: DataConfig = field(default_factory=DataConfig)
    detection: DetectionThresholdsConfig = field(default_factory=DetectionThresholdsConfig)


class ConfigValidationError(Exception):
    """配置验证错误"""
    pass


class ConfigManager:
    """配置管理器

    支持：
    1. YAML 配置文件读取
    2. 命令行配置覆盖
    3. 默认配置生成
    4. 配置验证
    """

    DEFAULT_CONFIG_PATH = Path("config.yaml")
    CONFIG_DIR = Path("config")

    def __init__(self, config_path: Optional[str] = None):
        """初始化配置管理器

        Args:
            config_path: YAML 配置文件路径，默认为 config.yaml
        """
        self.config_path = Path(config_path) if config_path else self.DEFAULT_CONFIG_PATH
        self._config: Optional[AppConfig] = None
        self._cli_overrides: dict = {}

    def load(self, config_path: Optional[str] = None) -> AppConfig:
        """加载配置

        按优先级加载：
        1. 默认配置
        2. YAML 配置文件
        3. 命令行覆盖

        Args:
            config_path: 可选的配置文件路径，会覆盖实例化时指定的路径

        Returns:
            AppConfig: 加载后的配置对象
        """
        # 1. 获取默认配置
        self._config = self._create_default_config()

        # 2. 加载 YAML 配置（如果存在）
        if config_path:
            self.config_path = Path(config_path)

        yaml_config = self._load_yaml_config()
        if yaml_config:
            self._config = self._merge_yaml_config(self._config, yaml_config)

        # 3. 应用命令行覆盖
        if self._cli_overrides:
            self._config = self._apply_cli_overrides(self._config, self._cli_overrides)

        # 4. 验证配置
        self._validate_config(self._config)

        return self._config

    def _create_default_config(self) -> AppConfig:
        """创建默认配置"""
        return AppConfig()

    def _load_yaml_config(self) -> Optional[dict]:
        """加载 YAML 配置文件

        Returns:
            dict 或 None：解析后的配置字典
        """
        if not self.config_path.exists():
            return None

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigValidationError(f"YAML 配置文件解析失败: {e}")
        except IOError as e:
            raise ConfigValidationError(f"无法读取配置文件: {e}")

    def _merge_yaml_config(self, config: AppConfig, yaml_dict: dict) -> AppConfig:
        """合并 YAML 配置到默认配置

        Args:
            config: 当前配置对象
            yaml_dict: YAML 解析出的字典

        Returns:
            AppConfig: 合并后的配置对象
        """
        if not yaml_dict:
            return config

        # 合并 time_window
        if "time_window" in yaml_dict:
            tw = yaml_dict["time_window"]
            if isinstance(tw, dict):
                for key, value in tw.items():
                    if hasattr(config.time_window, key):
                        setattr(config.time_window, key, value)

        # 合并 breakpoint
        if "breakpoint" in yaml_dict:
            bp = yaml_dict["breakpoint"]
            if isinstance(bp, dict):
                for key, value in bp.items():
                    if hasattr(config.breakpoint, key):
                        setattr(config.breakpoint, key, value)

        # 合并 output
        if "output" in yaml_dict:
            out = yaml_dict["output"]
            if isinstance(out, dict):
                for key, value in out.items():
                    if hasattr(config.output, key):
                        setattr(config.output, key, value)

        # 合并 data
        if "data" in yaml_dict:
            data = yaml_dict["data"]
            if isinstance(data, dict):
                for key, value in data.items():
                    if hasattr(config.data, key):
                        setattr(config.data, key, value)

        # 合并 detection
        if "detection" in yaml_dict:
            det = yaml_dict["detection"]
            if isinstance(det, dict):
                for key, value in det.items():
                    if hasattr(config.detection, key):
                        setattr(config.detection, key, value)

        return config

    def set_cli_overrides(self, **kwargs) -> "ConfigManager":
        """设置命令行覆盖参数

        该方法支持链式调用

        Args:
            **kwargs: 要覆盖的配置参数，例如 time_window__order_bill_gap_max=7200

        Returns:
            ConfigManager: 返回自身用于链式调用

        Note:
            参数名使用双下划线表示嵌套，例如：
            - time_window__order_bill_gap_max
            - detection__gap_threshold_order_bill
        """
        self._cli_overrides.update(kwargs)
        return self

    def _apply_cli_overrides(self, config: AppConfig, overrides: dict) -> AppConfig:
        """应用命令行覆盖

        Args:
            config: 当前配置对象
            overrides: 覆盖参数字典

        Returns:
            AppConfig: 应用覆盖后的配置对象
        """
        for key, value in overrides.items():
            # 解析嵌套键（例如 time_window__order_bill_gap_max）
            parts = key.split("__")

            if len(parts) == 1:
                # 顶层属性（如 data.date_format）
                if hasattr(config, parts[0]):
                    setattr(config, parts[0], value)
            elif len(parts) == 2:
                # 二级属性（如 time_window.order_bill_gap_max）
                section_name, attr_name = parts
                if hasattr(config, section_name):
                    section = getattr(config, section_name)
                    if hasattr(section, attr_name):
                        setattr(section, attr_name, value)

        return config

    def _validate_config(self, config: AppConfig) -> None:
        """验证配置有效性

        Args:
            config: 要验证的配置对象

        Raises:
            ConfigValidationError: 配置无效时抛出
        """
        # 验证时间窗口配置
        if config.time_window.order_bill_gap_max <= 0:
            raise ConfigValidationError("time_window.order_bill_gap_max 必须大于 0")
        if config.time_window.order_nursing_gap_max <= 0:
            raise ConfigValidationError("time_window.order_nursing_gap_max 必须大于 0")
        if config.time_window.bill_nursing_gap_max <= 0:
            raise ConfigValidationError("time_window.bill_nursing_gap_max 必须大于 0")

        # 验证断点检测配置
        if not 0 <= config.breakpoint.severity_threshold_high <= 1:
            raise ConfigValidationError("breakpoint.severity_threshold_high 必须在 0-1 之间")
        if not 0 <= config.breakpoint.severity_threshold_medium <= 1:
            raise ConfigValidationError("breakpoint.severity_threshold_medium 必须在 0-1 之间")
        if config.breakpoint.time_gap_threshold <= 0:
            raise ConfigValidationError("breakpoint.time_gap_threshold 必须大于 0")
        if config.breakpoint.min_events_for_detection < 1:
            raise ConfigValidationError("breakpoint.min_events_for_detection 必须大于等于 1")

        # 验证输出配置
        if config.output.report_format not in ["html", "markdown", "both"]:
            raise ConfigValidationError("output.report_format 必须是 html, markdown 或 both")

        # 验证数据配置
        if not config.data.date_format:
            raise ConfigValidationError("data.date_format 不能为空")

        # 验证检测阈值配置
        if config.detection.gap_threshold_order_bill <= 0:
            raise ConfigValidationError("detection.gap_threshold_order_bill 必须大于 0")
        if config.detection.gap_threshold_order_nursing <= 0:
            raise ConfigValidationError("detection.gap_threshold_order_nursing 必须大于 0")
        if config.detection.gap_threshold_bill_nursing <= 0:
            raise ConfigValidationError("detection.gap_threshold_bill_nursing 必须大于 0")
        if config.detection.same_type_max_gap <= 0:
            raise ConfigValidationError("detection.same_type_max_gap 必须大于 0")
        if config.detection.order_contradiction_tolerance < 0:
            raise ConfigValidationError("detection.order_contradiction_tolerance 必须大于等于 0")
        if config.detection.score_high < 0 or config.detection.score_high > 100:
            raise ConfigValidationError("detection.score_high 必须在 0-100 之间")
        if config.detection.score_medium < 0 or config.detection.score_medium > 100:
            raise ConfigValidationError("detection.score_medium 必须在 0-100 之间")

    def generate_default_config_file(self, output_path: Optional[str] = None) -> str:
        """生成默认配置文件

        Args:
            output_path: 输出路径，默认为 config.yaml

        Returns:
            str: 生成的配置文件路径
        """
        output_path = Path(output_path) if output_path else self.DEFAULT_CONFIG_PATH

        config_dict = {
            "# 跨系统时间线可疑断点检测器配置文件": None,
            "# 配置文件版本": "1.0",
            "time_window": {
                "order_bill_gap_max": 3600,
                "order_nursing_gap_max": 7200,
                "bill_nursing_gap_max": 3600,
            },
            "breakpoint": {
                "severity_threshold_high": 0.8,
                "severity_threshold_medium": 0.5,
                "time_gap_threshold": 1800,
                "min_events_for_detection": 3,
            },
            "output": {
                "output_dir": "output",
                "report_format": "html",
                "include_suggestions": True,
                "visualizer_theme": "default",
            },
            "data": {
                "date_format": "%Y-%m-%d %H:%M:%S",
                "encoding": "utf-8-sig",
                "patient_id_column": "patient_id",
                "time_column": "time",
            },
            "detection": {
                "gap_threshold_order_bill": 7200,
                "gap_threshold_order_nursing": 14400,
                "gap_threshold_bill_nursing": 7200,
                "same_type_max_gap": 86400,
                "order_contradiction_tolerance": 60,
                "score_high": 70,
                "score_medium": 40,
            },
        }

        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(config_dict, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

        return str(output_path)

    def get_config(self) -> AppConfig:
        """获取当前配置

        Returns:
            AppConfig: 当前配置对象
        """
        if self._config is None:
            self._config = self.load()
        return self._config

    @staticmethod
    def create_from_cli(args) -> "ConfigManager":
        """从命令行参数创建配置管理器

        Args:
            args: argparse 解析后的参数对象

        Returns:
            ConfigManager: 配置管理器实例
        """
        manager = ConfigManager()

        # 从命令行参数构建覆盖字典
        overrides = {}

        # 检查是否有配置文件参数（需要先添加到 argparse）
        if hasattr(args, "config") and args.config:
            manager.config_path = Path(args.config)

        # 检查是否有检测阈值参数
        if hasattr(args, "gap_threshold_order_bill") and args.gap_threshold_order_bill:
            overrides["detection__gap_threshold_order_bill"] = args.gap_threshold_order_bill
        if hasattr(args, "gap_threshold_order_nursing") and args.gap_threshold_order_nursing:
            overrides["detection__gap_threshold_order_nursing"] = args.gap_threshold_order_nursing
        if hasattr(args, "gap_threshold_bill_nursing") and args.gap_threshold_bill_nursing:
            overrides["detection__gap_threshold_bill_nursing"] = args.gap_threshold_bill_nursing
        if hasattr(args, "same_type_max_gap") and args.same_type_max_gap:
            overrides["detection__same_type_max_gap"] = args.same_type_max_gap

        # 应用覆盖
        if overrides:
            manager.set_cli_overrides(**overrides)

        return manager


def load_config(config_path: Optional[str] = None) -> AppConfig:
    """便捷函数：加载配置

    Args:
        config_path: 配置文件路径

    Returns:
        AppConfig: 配置对象
    """
    manager = ConfigManager(config_path)
    return manager.load()


def generate_config_file(output_path: Optional[str] = None) -> str:
    """便捷函数：生成默认配置文件

    Args:
        output_path: 输出路径

    Returns:
        str: 生成的配置文件路径
    """
    manager = ConfigManager()
    return manager.generate_default_config_file(output_path)
