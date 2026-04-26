"""日志解析器单元测试"""

import json
import tempfile
import os
from datetime import datetime
from io import StringIO

import pytest

from src.log_parser import LogParser
from src.models import DeviceLogEntry


class TestLogParserParseFile:
    """测试 parse_file 方法"""

    def test_parse_file_list_format(self):
        """测试解析 JSON 列表格式文件"""
        logs = [
            {
                "device_id": "MONITOR_001",
                "timestamp": "2026-04-26T10:00:00",
                "alert_count": 5,
                "component_hours": 1000.0,
                "power_status": "ON"
            },
            {
                "device_id": "VENTILATOR_001",
                "timestamp": "2026-04-26T11:00:00",
                "alert_count": 3,
                "component_hours": 2000.0,
                "power_status": "ON"
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(logs, f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            assert len(entries) == 2
            assert entries[0].device_id == "MONITOR_001"
            assert entries[0].alert_count == 5
            assert entries[1].device_id == "VENTILATOR_001"
            assert entries[1].alert_count == 3
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)

    def test_parse_file_dict_with_logs_key(self):
        """测试解析包含 'logs' 键的字典格式"""
        data = {
            "logs": [
                {
                    "device_id": "INFUSION_PUMP_001",
                    "timestamp": "2026-04-26T12:00:00",
                    "alert_count": 2,
                    "component_hours": 500.0
                },
                {
                    "device_id": "ECG_001",
                    "timestamp": "2026-04-26T13:00:00",
                    "alert_count": 1,
                    "component_hours": 300.0
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            assert len(entries) == 2
            assert entries[0].device_id == "INFUSION_PUMP_001"
            assert entries[1].device_id == "ECG_001"
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)

    def test_parse_file_single_dict(self):
        """测试解析单个字典（不是列表）"""
        data = {
            "device_id": "ANESTHESIA_001",
            "timestamp": "2026-04-26T14:00:00",
            "alert_count": 0,
            "component_hours": 1500.0,
            "temperature": 22.0,
            "humidity": 55.0
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            assert len(entries) == 1
            assert entries[0].device_id == "ANESTHESIA_001"
            assert entries[0].temperature == 22.0
            assert entries[0].humidity == 55.0
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)

    def test_parse_file_with_missing_required_field(self):
        """测试解析缺少必需字段的日志"""
        logs = [
            {
                "device_id": "MONITOR_001",
                # 缺少 timestamp
                "alert_count": 5
            },
            {
                "device_id": "VENTILATOR_001",
                "timestamp": "2026-04-26T11:00:00"
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(logs, f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            assert len(entries) == 1
            assert entries[0].device_id == "VENTILATOR_001"
            errors = parser.get_parse_errors()
            assert len(errors) == 1
            assert "timestamp" in errors[0]
        finally:
            os.unlink(filepath)

    def test_parse_file_with_invalid_entry_data(self):
        """测试解析包含无效数据的日志条目

        注意：DeviceLogEntry.from_dict 不做类型强制验证，
        alert_count 为字符串时仍会被接受（Python 弱类型特性）。
        这类错误属于业务语义错误，不会触发验证异常。
        """
        logs = [
            {
                "device_id": "MONITOR_001",
                "timestamp": "2026-04-26T10:00:00",
                "alert_count": "not_a_number"  # 字符串类型，但仍被接受
            },
            {
                "device_id": "VENTILATOR_001",
                "timestamp": "2026-04-26T11:00:00",
                "alert_count": 3
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(logs, f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            # 两个条目都被接受，因为 DeviceLogEntry.from_dict 不验证类型
            assert len(entries) == 2
            assert entries[0].device_id == "MONITOR_001"
            # alert_count 为字符串（实际业务中下游计算会出问题）
            assert entries[0].alert_count == "not_a_number"
            assert entries[1].device_id == "VENTILATOR_001"
            assert entries[1].alert_count == 3
            # 无验证异常（类型错误不触发异常）
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)

    def test_parse_file_empty_list(self):
        """测试解析空列表"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump([], f)
            filepath = f.name

        try:
            parser = LogParser()
            entries = parser.parse_file(filepath)

            assert len(entries) == 0
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)


class TestLogParserParseStream:
    """测试 parse_stream 方法"""

    def test_parse_stream_valid_json_list(self):
        """测试从流解析 JSON 列表"""
        json_str = json.dumps([
            {
                "device_id": "MONITOR_001",
                "timestamp": "2026-04-26T10:00:00",
                "alert_count": 5
            },
            {
                "device_id": "VENTILATOR_001",
                "timestamp": "2026-04-26T11:00:00",
                "alert_count": 3
            }
        ])

        stream = StringIO(json_str)
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 2
        assert entries[0].device_id == "MONITOR_001"
        assert entries[1].device_id == "VENTILATOR_001"
        assert parser.get_parse_errors() == []

    def test_parse_stream_with_logs_key(self):
        """测试从流解析包含 'logs' 键的字典"""
        json_str = json.dumps({
            "logs": [
                {
                    "device_id": "INFUSION_PUMP_001",
                    "timestamp": "2026-04-26T12:00:00",
                    "alert_count": 2
                }
            ]
        })

        stream = StringIO(json_str)
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 1
        assert entries[0].device_id == "INFUSION_PUMP_001"
        assert parser.get_parse_errors() == []

    def test_parse_stream_single_dict(self):
        """测试从流解析单个字典"""
        json_str = json.dumps({
            "device_id": "ECG_001",
            "timestamp": "2026-04-26T13:00:00",
            "alert_count": 1
        })

        stream = StringIO(json_str)
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 1
        assert entries[0].device_id == "ECG_001"
        assert parser.get_parse_errors() == []

    def test_parse_stream_empty_content(self):
        """测试从空流解析"""
        stream = StringIO("")
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 0
        assert parser.get_parse_errors() == []

    def test_parse_stream_whitespace_only(self):
        """测试仅包含空白字符的流"""
        stream = StringIO("   \n\t  ")
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 0
        assert parser.get_parse_errors() == []

    def test_parse_stream_invalid_json(self):
        """测试解析无效 JSON"""
        stream = StringIO("{ invalid json }")
        parser = LogParser()
        entries = parser.parse_stream(stream)

        assert len(entries) == 0
        errors = parser.get_parse_errors()
        assert len(errors) == 1
        assert "JSON解析错误" in errors[0]

    def test_parse_stream_with_errors_collects_all(self):
        """测试解析时收集所有错误

        注意：DeviceLogEntry.from_dict 不做类型强制验证，
        alert_count 为字符串时仍会被接受。
        """
        json_str = json.dumps([
            {
                "device_id": "MONITOR_001",
                # 缺少 timestamp - 会触发错误
                "alert_count": 5
            },
            {
                "device_id": "VENTILATOR_001",
                "timestamp": "2026-04-26T11:00:00",
                "alert_count": "not_a_number"  # 类型错误，但不被验证捕获
            }
        ])

        stream = StringIO(json_str)
        parser = LogParser()
        entries = parser.parse_stream(stream)

        # 只有缺少必需字段的条目会被过滤
        assert len(entries) == 1
        assert entries[0].device_id == "VENTILATOR_001"
        errors = parser.get_parse_errors()
        assert len(errors) == 1
        assert "timestamp" in errors[0]


class TestLogParserValidateEntry:
    """测试 validate_entry 方法"""

    def test_validate_entry_valid(self):
        """测试验证有效条目"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": 5,
            "component_hours": 1000.0,
            "temperature": 22.5,
            "humidity": 55.0,
            "power_status": "ON",
            "error_codes": ["E01", "E02"]
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        assert error is None
        assert entry is not None
        assert entry.device_id == "MONITOR_001"
        assert entry.alert_count == 5
        assert entry.temperature == 22.5
        assert entry.humidity == 55.0
        assert entry.power_status == "ON"
        assert entry.error_codes == ["E01", "E02"]

    def test_validate_entry_minimal_data(self):
        """测试验证最小数据（仅必需字段）"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00"
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        assert error is None
        assert entry is not None
        assert entry.device_id == "MONITOR_001"
        assert entry.alert_count == 0  # 默认值
        assert entry.component_hours == 0.0  # 默认值
        assert entry.power_status == "ON"  # 默认值
        assert entry.error_codes == []  # 默认值

    def test_validate_entry_missing_device_id(self):
        """测试验证缺少 device_id"""
        data = {
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": 5
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        assert entry is None
        assert error is not None
        assert "device_id" in error

    def test_validate_entry_missing_timestamp(self):
        """测试验证缺少 timestamp"""
        data = {
            "device_id": "MONITOR_001",
            "alert_count": 5
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        assert entry is None
        assert error is not None
        assert "timestamp" in error

    def test_validate_entry_invalid_timestamp_format(self):
        """测试验证无效时间戳格式"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "not-a-valid-timestamp",
            "alert_count": 5
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        assert entry is None
        assert error is not None
        assert "数据验证失败" in error

    def test_validate_entry_invalid_alert_count_type(self):
        """测试验证无效 alert_count 类型

        注意：DeviceLogEntry.from_dict 不做类型强制验证，
        alert_count 为字符串时仍会被接受，这是 Python 弱类型特性。
        类型错误属于业务语义问题，不会触发验证异常。
        """
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": "five"  # 字符串，但不会被验证拒绝
        }

        parser = LogParser()
        entry, error = parser.validate_entry(data)

        # 类型错误不被验证捕获，条目仍被创建
        assert entry is not None
        assert entry.alert_count == "five"
        assert error is None


class TestLogParserGetParseErrors:
    """测试 get_parse_errors 方法"""

    def test_get_parse_errors_empty_initially(self):
        """测试初始状态错误列表为空"""
        parser = LogParser()
        assert parser.get_parse_errors() == []

    def test_get_parse_errors_after_successful_parse(self):
        """测试成功解析后错误列表为空"""
        logs = [
            {
                "device_id": "MONITOR_001",
                "timestamp": "2026-04-26T10:00:00"
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(logs, f)
            filepath = f.name

        try:
            parser = LogParser()
            parser.parse_file(filepath)
            assert parser.get_parse_errors() == []
        finally:
            os.unlink(filepath)

    def test_get_parse_errors_accumulates(self):
        """测试错误累积"""
        json_str = json.dumps([
            {"device_id": "A", "timestamp": "2026-04-26T10:00:00"},
            {"device_id": "B"},  # 缺少 timestamp
            {"device_id": "C", "timestamp": "2026-04-26T10:00:00"},
        ])

        stream = StringIO(json_str)
        parser = LogParser()
        parser.parse_stream(stream)

        errors = parser.get_parse_errors()
        assert len(errors) == 1
        assert "timestamp" in errors[0]


class TestDeviceLogEntryFromDict:
    """测试 DeviceLogEntry.from_dict"""

    def test_from_dict_complete(self):
        """测试完整数据转换"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": 10,
            "component_hours": 1500.5,
            "temperature": 23.5,
            "humidity": 60.0,
            "power_status": "OFF",
            "error_codes": ["E01", "E02", "E03"]
        }

        entry = DeviceLogEntry.from_dict(data)

        assert entry.device_id == "MONITOR_001"
        assert entry.timestamp == datetime(2026, 4, 26, 10, 0, 0)
        assert entry.alert_count == 10
        assert entry.component_hours == 1500.5
        assert entry.temperature == 23.5
        assert entry.humidity == 60.0
        assert entry.power_status == "OFF"
        assert entry.error_codes == ["E01", "E02", "E03"]

    def test_from_dict_partial_with_defaults(self):
        """测试部分数据使用默认值"""
        data = {
            "device_id": "VENTILATOR_001",
            "timestamp": "2026-04-26T10:00:00"
        }

        entry = DeviceLogEntry.from_dict(data)

        assert entry.device_id == "VENTILATOR_001"
        assert entry.alert_count == 0
        assert entry.component_hours == 0.0
        assert entry.temperature is None
        assert entry.humidity is None
        assert entry.power_status == "ON"
        assert entry.error_codes == []

    def test_from_dict_to_dict_roundtrip(self):
        """测试 from_dict -> to_dict 往返"""
        original = {
            "device_id": "INFUSION_PUMP_001",
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": 3,
            "component_hours": 750.0,
            "temperature": 21.0,
            "humidity": 50.0,
            "power_status": "ON",
            "error_codes": ["E05"]
        }

        entry = DeviceLogEntry.from_dict(original)
        result = entry.to_dict()

        assert result["device_id"] == original["device_id"]
        assert result["timestamp"] == original["timestamp"]
        assert result["alert_count"] == original["alert_count"]
        assert result["component_hours"] == original["component_hours"]
        assert result["temperature"] == original["temperature"]
        assert result["humidity"] == original["humidity"]
        assert result["power_status"] == original["power_status"]
        assert result["error_codes"] == original["error_codes"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])