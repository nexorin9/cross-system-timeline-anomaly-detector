"""CSV 数据加载模块 - 医嘱、计费、护理记录的 CSV 加载器"""
import csv
import sys
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models import TimelineEvent, EventType
from src.logger import get_logger

# 获取日志器
logger = get_logger("loaders")


class ColumnMapping:
    """列名映射配置"""

    # 医嘱 CSV 列名映射（支持多种常见列名）
    ORDER_MAPPING = {
        "patient_id": ["patient_id", "患者ID", "patientid", "pid"],
        "time": ["order_time", "医嘱时间", "下单时间", "时间", "datetime", "create_time"],
        "event_name": ["order_name", "医嘱名称", "医嘱项目", "项目名称", "item_name", "order_item"],
        "event_id": ["order_id", "医嘱ID", "id", "serial_no"],
        "event_data": ["order_type", "医嘱类型", "order_content", " dosage", "frequency", "用法", "频率"],
    }

    # 计费 CSV 列名映射
    BILL_MAPPING = {
        "patient_id": ["patient_id", "患者ID", "patientid", "pid"],
        "time": ["bill_time", "计费时间", "收费时间", "时间", "datetime", "charge_time"],
        "event_name": ["item_name", "收费项目", "项目名称", "bill_item", "费用名称", "charge_name"],
        "event_id": ["bill_id", "计费ID", "id", "charge_id", "bill_no"],
        "event_data": ["amount", "金额", "charge", "fee", "price", "数量", "quantity"],
    }

    # 护理记录 CSV 列名映射
    NURSING_MAPPING = {
        "patient_id": ["patient_id", "患者ID", "patientid", "pid"],
        "time": ["record_time", "记录时间", "护理时间", "时间", "datetime", "nursing_time"],
        "event_name": ["nursing_action", "护理操作", "护理项目", "action_name", "record_type"],
        "event_id": ["record_id", "记录ID", "id", "nursing_id"],
        "event_data": ["content", "护理内容", "record_content", "description", "备注"],
    }


class BaseLoader(ABC):
    """CSV 加载器基类"""

    def __init__(self, file_path: str, date_format: str = "%Y-%m-%d %H:%M:%S", encoding: str = "utf-8-sig"):
        """初始化加载器

        Args:
            file_path: CSV 文件路径
            date_format: 日期格式字符串
            encoding: 文件编码
        """
        self.file_path = Path(file_path)
        self.date_format = date_format
        self.encoding = encoding
        self._column_mapping: dict[str, list[str]] = {}
        self._event_type: EventType = EventType.ORDER

    @abstractmethod
    def get_event_type(self) -> EventType:
        """返回事件类型"""
        pass

    def _find_column(self, df_columns: list[str], mapping_key: str) -> Optional[str]:
        """根据映射查找实际列名

        Args:
            df_columns: DataFrame 的列名列表
            mapping_key: 映射配置键名

        Returns:
            匹配的列名，未找到返回 None
        """
        possible_names = self._column_mapping.get(mapping_key, [])
        for col in df_columns:
            col_stripped = col.strip()
            for possible in possible_names:
                if col_stripped == possible.strip():
                    return col
        return None

    def _parse_datetime(self, time_str: str) -> datetime:
        """解析日期时间字符串

        Args:
            time_str: 日期时间字符串

        Returns:
            datetime 对象

        Raises:
            ValueError: 无法解析日期格式
        """
        time_str = str(time_str).strip()

        # 尝试配置的格式
        for fmt in [self.date_format, "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d %H:%M:%S"]:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            return datetime.fromisoformat(time_str.replace("/", "-"))
        except ValueError:
            pass

        raise ValueError(f"无法解析日期时间: {time_str}")

    def _load_csv_raw(self) -> list[dict[str, str]]:
        """原始 CSV 加载

        Returns:
            字典列表，每行一个字典
        """
        if not self.file_path.exists():
            raise FileNotFoundError(f"文件不存在: {self.file_path}")

        rows = []
        with open(self.file_path, "r", encoding=self.encoding, newline="", errors="replace") as f:
            reader = csv.DictReader(f)
            for line_num, row in enumerate(reader, start=2):  # start=2 因为第一行是表头
                rows.append((line_num, row))
        return rows

    def load(self) -> list[TimelineEvent]:
        """加载 CSV 文件并转换为 TimelineEvent 列表

        Returns:
            TimelineEvent 列表
        """
        raw_data = self._load_csv_raw()
        if not raw_data:
            return []

        # 获取列名（从第一行获取）
        first_row = raw_data[0][1]
        df_columns = list(first_row.keys())

        # 查找各字段对应的列名
        col_patient_id = self._find_column(df_columns, "patient_id")
        col_time = self._find_column(df_columns, "time")
        col_event_name = self._find_column(df_columns, "event_name")
        col_event_id = self._find_column(df_columns, "event_id")
        col_event_data = self._find_column(df_columns, "event_data")

        # 验证必填字段
        missing_fields = []
        if not col_patient_id:
            missing_fields.append("patient_id")
        if not col_time:
            missing_fields.append("time")
        if not col_event_name:
            missing_fields.append("event_name")

        if missing_fields:
            raise ValueError(
                f"CSV 文件缺少必要列: {', '.join(missing_fields)}。"
                f"请确保文件包含以下列之一: patient_id, time, event_name。"
                f"实际列名: {df_columns}"
            )

        events = []
        for line_num, row in raw_data:
            try:
                # 解析各字段
                patient_id = str(row.get(col_patient_id, "")).strip()
                time_str = row.get(col_time, "")
                event_name = str(row.get(col_event_name, "")).strip()
                event_id = str(row.get(col_event_id, f"auto_{line_num}")).strip()
                event_data = {}

                # 解析事件附加数据
                if col_event_data and row.get(col_event_data):
                    event_data["raw_data"] = row.get(col_event_data, "")

                # 添加其他未映射的列到 event_data
                for key, val in row.items():
                    if key not in [col_patient_id, col_time, col_event_name, col_event_id, col_event_data]:
                        if val and val.strip():
                            event_data[key] = val.strip()

                # 解析时间
                event_time = self._parse_datetime(time_str)

                # 创建事件对象
                event = TimelineEvent(
                    event_id=event_id,
                    patient_id=patient_id,
                    event_type=self.get_event_type(),
                    event_time=event_time,
                    event_name=event_name,
                    event_data=event_data,
                    source_file=str(self.file_path),
                    source_line=line_num,
                )
                events.append(event)

            except Exception as e:
                # 跳过解析错误的行，记录警告
                logger.warning(f"第 {line_num} 行解析失败: {e}")
                continue

        return events


class OrderLoader(BaseLoader):
    """医嘱 CSV 加载器"""

    def __init__(self, file_path: str, date_format: str = "%Y-%m-%d %H:%M:%S", encoding: str = "utf-8-sig"):
        super().__init__(file_path, date_format, encoding)
        self._column_mapping = ColumnMapping.ORDER_MAPPING
        self._event_type = EventType.ORDER

    def get_event_type(self) -> EventType:
        return EventType.ORDER


class BillLoader(BaseLoader):
    """计费 CSV 加载器"""

    def __init__(self, file_path: str, date_format: str = "%Y-%m-%d %H:%M:%S", encoding: str = "utf-8-sig"):
        super().__init__(file_path, date_format, encoding)
        self._column_mapping = ColumnMapping.BILL_MAPPING
        self._event_type = EventType.BILL

    def get_event_type(self) -> EventType:
        return EventType.BILL


class NursingLoader(BaseLoader):
    """护理记录 CSV 加载器"""

    def __init__(self, file_path: str, date_format: str = "%Y-%m-%d %H:%M:%S", encoding: str = "utf-8-sig"):
        super().__init__(file_path, date_format, encoding)
        self._column_mapping = ColumnMapping.NURSING_MAPPING
        self._event_type = EventType.NURSING

    def get_event_type(self) -> EventType:
        return EventType.NURSING


def load_all(
    orders_path: Optional[str] = None,
    bills_path: Optional[str] = None,
    nursing_path: Optional[str] = None,
    date_format: str = "%Y-%m-%d %H:%M:%S",
    encoding: str = "utf-8-sig",
) -> list[TimelineEvent]:
    """统一加载所有 CSV 文件

    Args:
        orders_path: 医嘱 CSV 文件路径
        bills_path: 计费 CSV 文件路径
        nursing_path: 护理记录 CSV 文件路径
        date_format: 日期格式
        encoding: 文件编码

    Returns:
        所有 TimelineEvent 列表
    """
    all_events = []

    # 加载医嘱
    if orders_path:
        try:
            loader = OrderLoader(orders_path, date_format, encoding)
            events = loader.load()
            all_events.extend(events)
            logger.info(f"医嘱: 加载了 {len(events)} 条记录")
        except FileNotFoundError:
            logger.warning(f"医嘱文件不存在: {orders_path}")
        except Exception as e:
            logger.warning(f"加载医嘱文件失败: {e}")

    # 加载计费
    if bills_path:
        try:
            loader = BillLoader(bills_path, date_format, encoding)
            events = loader.load()
            all_events.extend(events)
            logger.info(f"计费: 加载了 {len(events)} 条记录")
        except FileNotFoundError:
            logger.warning(f"计费文件不存在: {bills_path}")
        except Exception as e:
            logger.warning(f"加载计费文件失败: {e}")

    # 加载护理记录
    if nursing_path:
        try:
            loader = NursingLoader(nursing_path, date_format, encoding)
            events = loader.load()
            all_events.extend(events)
            logger.info(f"护理: 加载了 {len(events)} 条记录")
        except FileNotFoundError:
            logger.warning(f"护理记录文件不存在: {nursing_path}")
        except Exception as e:
            logger.warning(f"加载护理记录文件失败: {e}")

    return all_events
