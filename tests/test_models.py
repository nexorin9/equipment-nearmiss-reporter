"""数据模型单元测试"""

from datetime import datetime
from src.models import (
    DeviceLogEntry,
    DeviceInfo,
    NearMissEvent,
    EventSeverity,
    EventType,
)


class TestDeviceLogEntry:
    """测试 DeviceLogEntry 数据类"""

    def test_from_dict_complete(self):
        """测试从完整字典创建实例"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00",
            "alert_count": 5,
            "component_hours": 1234.5,
            "temperature": 22.5,
            "humidity": 55.0,
            "power_status": "ON",
            "error_codes": ["E001", "E002"]
        }
        entry = DeviceLogEntry.from_dict(data)

        assert entry.device_id == "MONITOR_001"
        assert entry.timestamp == datetime(2026, 4, 26, 10, 0, 0)
        assert entry.alert_count == 5
        assert entry.component_hours == 1234.5
        assert entry.temperature == 22.5
        assert entry.humidity == 55.0
        assert entry.power_status == "ON"
        assert entry.error_codes == ["E001", "E002"]

    def test_from_dict_partial(self):
        """测试从部分字段字典创建实例（使用默认值）"""
        data = {
            "device_id": "MONITOR_001",
            "timestamp": "2026-04-26T10:00:00"
        }
        entry = DeviceLogEntry.from_dict(data)

        assert entry.device_id == "MONITOR_001"
        assert entry.timestamp == datetime(2026, 4, 26, 10, 0, 0)
        assert entry.alert_count == 0
        assert entry.component_hours == 0.0
        assert entry.temperature is None
        assert entry.humidity is None
        assert entry.power_status == "ON"
        assert entry.error_codes == []

    def test_to_dict(self):
        """测试转换为字典"""
        entry = DeviceLogEntry(
            device_id="MONITOR_001",
            timestamp=datetime(2026, 4, 26, 10, 0, 0),
            alert_count=5,
            component_hours=1234.5,
            temperature=22.5,
            humidity=55.0,
            power_status="ON",
            error_codes=["E001", "E002"]
        )
        result = entry.to_dict()

        assert result["device_id"] == "MONITOR_001"
        assert result["timestamp"] == "2026-04-26T10:00:00"
        assert result["alert_count"] == 5
        assert result["component_hours"] == 1234.5
        assert result["temperature"] == 22.5
        assert result["humidity"] == 55.0
        assert result["power_status"] == "ON"
        assert result["error_codes"] == ["E001", "E002"]

    def test_from_dict_to_dict_roundtrip(self):
        """测试往返序列化（from_dict -> to_dict）"""
        original_data = {
            "device_id": "VENTILATOR_002",
            "timestamp": "2026-04-26T14:30:00",
            "alert_count": 12,
            "component_hours": 4500.0,
            "temperature": 20.0,
            "humidity": 60.0,
            "power_status": "OFF",
            "error_codes": ["E101"]
        }
        entry = DeviceLogEntry.from_dict(original_data)
        result = entry.to_dict()

        assert result == original_data

    def test_to_dict_preserves_none_values(self):
        """测试 None 值在序列化时保持为 None"""
        entry = DeviceLogEntry(
            device_id="MONITOR_001",
            timestamp=datetime(2026, 4, 26, 10, 0, 0),
            temperature=None,
            humidity=None,
            error_codes=[]
        )
        result = entry.to_dict()

        assert result["temperature"] is None
        assert result["humidity"] is None


class TestDeviceInfo:
    """测试 DeviceInfo 数据类"""

    def test_from_dict_complete(self):
        """测试从完整字典创建设备台账实例"""
        data = {
            "device_id": "MONITOR_001",
            "device_name": "病人监护仪",
            "device_type": "监护仪",
            "department": "ICU",
            "maintenance_due_hours": 5000.0
        }
        info = DeviceInfo.from_dict(data)

        assert info.device_id == "MONITOR_001"
        assert info.device_name == "病人监护仪"
        assert info.device_type == "监护仪"
        assert info.department == "ICU"
        assert info.maintenance_due_hours == 5000.0

    def test_from_dict_partial(self):
        """测试从部分字段字典创建（使用默认值）"""
        data = {
            "device_id": "MONITOR_001",
            "device_name": "病人监护仪",
            "device_type": "监护仪",
            "department": "ICU"
        }
        info = DeviceInfo.from_dict(data)

        assert info.device_id == "MONITOR_001"
        assert info.maintenance_due_hours == 5000.0  # 默认值

    def test_to_dict(self):
        """测试转换为字典"""
        info = DeviceInfo(
            device_id="MONITOR_001",
            device_name="病人监护仪",
            device_type="监护仪",
            department="ICU",
            maintenance_due_hours=5000.0
        )
        result = info.to_dict()

        assert result["device_id"] == "MONITOR_001"
        assert result["device_name"] == "病人监护仪"
        assert result["device_type"] == "监护仪"
        assert result["department"] == "ICU"
        assert result["maintenance_due_hours"] == 5000.0

    def test_from_dict_to_dict_roundtrip(self):
        """测试往返序列化"""
        original_data = {
            "device_id": "ANESTHESIA_003",
            "device_name": "麻醉机",
            "device_type": "麻醉机",
            "department": "手术室",
            "maintenance_due_hours": 3000.0
        }
        info = DeviceInfo.from_dict(original_data)
        result = info.to_dict()

        assert result == original_data


class TestNearMissEvent:
    """测试 NearMissEvent 数据类"""

    def test_from_dict_complete(self):
        """测试从完整字典创建 NearMissEvent 实例"""
        data = {
            "device_id": "MONITOR_001",
            "event_type": "ALERT_FREQUENCY",
            "severity": "WARNING",
            "description": "告警频率异常",
            "raw_data": {"alert_count": 15, "threshold": 10},
            "timestamp": "2026-04-26T10:00:00",
            "risk_score": 0.75
        }
        event = NearMissEvent.from_dict(data)

        assert event.device_id == "MONITOR_001"
        assert event.event_type == EventType.ALERT_FREQUENCY
        assert event.severity == EventSeverity.WARNING
        assert event.description == "告警频率异常"
        assert event.raw_data == {"alert_count": 15, "threshold": 10}
        assert event.timestamp == datetime(2026, 4, 26, 10, 0, 0)
        assert event.risk_score == 0.75

    def test_from_dict_partial(self):
        """测试从部分字段字典创建（可选字段为空）"""
        data = {
            "device_id": "MONITOR_001",
            "event_type": "COMPONENT_WEAR",
            "severity": "CRITICAL",
            "description": "部件寿命超限",
            "raw_data": {},
            "timestamp": "2026-04-26T10:00:00"
        }
        event = NearMissEvent.from_dict(data)

        assert event.risk_score is None

    def test_to_dict(self):
        """测试转换为字典"""
        event = NearMissEvent(
            device_id="MONITOR_001",
            event_type=EventType.ALERT_FREQUENCY,
            severity=EventSeverity.WARNING,
            description="告警频率异常",
            raw_data={"alert_count": 15},
            timestamp=datetime(2026, 4, 26, 10, 0, 0),
            risk_score=0.5
        )
        result = event.to_dict()

        assert result["device_id"] == "MONITOR_001"
        assert result["event_type"] == "ALERT_FREQUENCY"
        assert result["severity"] == "WARNING"
        assert result["description"] == "告警频率异常"
        assert result["raw_data"] == {"alert_count": 15}
        assert result["timestamp"] == "2026-04-26T10:00:00"
        assert result["risk_score"] == 0.5

    def test_to_dict_with_none_risk_score(self):
        """测试 risk_score 为 None 时序列化"""
        event = NearMissEvent(
            device_id="MONITOR_001",
            event_type=EventType.COMPONENT_WEAR,
            severity=EventSeverity.CRITICAL,
            description="部件寿命超限",
            raw_data={},
            timestamp=datetime(2026, 4, 26, 10, 0, 0)
        )
        result = event.to_dict()

        assert result["risk_score"] is None

    def test_from_dict_to_dict_roundtrip(self):
        """测试往返序列化"""
        original_data = {
            "device_id": "VENTILATOR_002",
            "event_type": "ENVIRONMENT_ANOMALY",
            "severity": "INFO",
            "description": "温度偏离标准范围",
            "raw_data": {"temperature": 27.5, "max": 26.0},
            "timestamp": "2026-04-26T15:00:00",
            "risk_score": 0.3
        }
        event = NearMissEvent.from_dict(original_data)
        result = event.to_dict()

        assert result == original_data


class TestEventSeverity:
    """测试 EventSeverity 枚举"""

    def test_enum_values(self):
        """测试枚举值"""
        assert EventSeverity.CRITICAL.value == "CRITICAL"
        assert EventSeverity.WARNING.value == "WARNING"
        assert EventSeverity.INFO.value == "INFO"

    def test_from_string(self):
        """测试从字符串创建枚举"""
        assert EventSeverity("CRITICAL") == EventSeverity.CRITICAL
        assert EventSeverity("WARNING") == EventSeverity.WARNING
        assert EventSeverity("INFO") == EventSeverity.INFO


class TestEventType:
    """测试 EventType 枚举"""

    def test_enum_values(self):
        """测试枚举值"""
        assert EventType.ALERT_FREQUENCY.value == "ALERT_FREQUENCY"
        assert EventType.COMPONENT_WEAR.value == "COMPONENT_WEAR"
        assert EventType.ENVIRONMENT_ANOMALY.value == "ENVIRONMENT_ANOMALY"
        assert EventType.POWER_CYCLE_ANOMALY.value == "POWER_CYCLE_ANOMALY"
        assert EventType.ERROR_CODE_CLUSTER.value == "ERROR_CODE_CLUSTER"

    def test_from_string(self):
        """测试从字符串创建枚举"""
        assert EventType("ALERT_FREQUENCY") == EventType.ALERT_FREQUENCY
        assert EventType("COMPONENT_WEAR") == EventType.COMPONENT_WEAR
        assert EventType("ENVIRONMENT_ANOMALY") == EventType.ENVIRONMENT_ANOMALY
