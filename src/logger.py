"""日志模块 - 统一日志配置"""
import logging
import sys
from pathlib import Path
from datetime import datetime


# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class LogManager:
    """日志管理器"""

    _instances = {}

    def __init__(self, name: str = "timeline_detector"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)

        # 避免重复添加 handler
        if not self.logger.handlers:
            # 控制台 handler
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            console_formatter = logging.Formatter(DEFAULT_FORMAT, DATE_FORMAT)
            console_handler.setFormatter(console_formatter)
            self.logger.addHandler(console_handler)

    @property
    def logger(self) -> logging.Logger:
        return self._logger

    @logger.setter
    def logger(self, value: logging.Logger):
        self._logger = value

    def set_level(self, level: int):
        """设置日志级别

        Args:
            level: logging.DEBUG, logging.INFO, logging.WARNING, logging.ERROR
        """
        self._logger.setLevel(level)
        for handler in self._logger.handlers:
            handler.setLevel(level)

    def add_file_handler(self, log_dir: str = "logs", filename: str = None):
        """添加文件 handler

        Args:
            log_dir: 日志目录
            filename: 日志文件名，默认使用日期命名
        """
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)

        if filename is None:
            filename = f"detector_{datetime.now().strftime('%Y%m%d')}.log"

        file_handler = logging.FileHandler(
            log_path / filename,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(DEFAULT_FORMAT, DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        self._logger.addHandler(file_handler)

    def debug(self, msg: str):
        self._logger.debug(msg)

    def info(self, msg: str):
        self._logger.info(msg)

    def warning(self, msg: str):
        self._logger.warning(msg)

    def error(self, msg: str):
        self._logger.error(msg)

    @classmethod
    def get_logger(cls, name: str = "timeline_detector") -> "LogManager":
        """获取指定名称的日志管理器（单例模式）"""
        if name not in cls._instances:
            cls._instances[name] = cls(name)
        return cls._instances[name]


# 便捷函数
def get_logger(name: str = "timeline_detector") -> LogManager:
    """获取日志管理器便捷函数"""
    return LogManager.get_logger(name)