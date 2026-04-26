"""设备日志解析器

支持从文件或标准输入读取JSON格式的设备日志。
"""

import json
import sys
from typing import List, Optional, TextIO

from .models import DeviceLogEntry


class LogParser:
    """设备日志解析器"""

    def __init__(self):
        self.parse_errors: List[str] = []

    def parse_file(self, filepath: str) -> List[DeviceLogEntry]:
        """从JSON文件读取并解析设备日志"""
        self.parse_errors = []
        entries = []

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            logs_data = data
        elif isinstance(data, dict) and "logs" in data:
            logs_data = data["logs"]
        else:
            logs_data = [data]

        for i, log_entry in enumerate(logs_data):
            entry, error = self._parse_entry(log_entry, i)
            if error:
                self.parse_errors.append(error)
            if entry:
                entries.append(entry)

        return entries

    def parse_stream(self, stream: TextIO) -> List[DeviceLogEntry]:
        """从标准输入或文件流读取日志"""
        self.parse_errors = []
        entries = []

        content = stream.read()
        if not content.strip():
            return entries

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            self.parse_errors.append(f"JSON解析错误: {e}")
            return entries

        if isinstance(data, list):
            logs_data = data
        elif isinstance(data, dict) and "logs" in data:
            logs_data = data["logs"]
        else:
            logs_data = [data]

        for i, log_entry in enumerate(logs_data):
            entry, error = self._parse_entry(log_entry, i)
            if error:
                self.parse_errors.append(error)
            if entry:
                entries.append(entry)

        return entries

    def _parse_entry(self, data: dict, index: int) -> tuple:
        """解析单个日志条目"""
        required_fields = ["device_id", "timestamp"]
        for field in required_fields:
            if field not in data:
                return None, f"第{index}条日志缺少必需字段: {field}"

        entry, error = self.validate_entry(data)
        return entry, error

    def validate_entry(self, data: dict) -> tuple:
        """验证并创建DeviceLogEntry"""
        try:
            entry = DeviceLogEntry.from_dict(data)
            return entry, None
        except Exception as e:
            return None, f"数据验证失败: {e}"

    def get_parse_errors(self) -> List[str]:
        """获取解析错误列表"""
        return self.parse_errors

    @staticmethod
    def is_interactive_input() -> bool:
        """检测是否为交互式输入（不是管道输入）"""
        return sys.stdin.isatty()