"""数据模型定义

包含设备日志条目、设备台账、Near-Miss事件等核心数据类。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class EventSeverity(Enum):
    """事件严重程度枚举"""
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class EventType(Enum):
    """Near-Miss事件类型枚举"""
    ALERT_FREQUENCY = "ALERT_FREQUENCY"          # 告警频率异常
    COMPONENT_WEAR = "COMPONENT_WEAR"            # 部件寿命异常
    ENVIRONMENT_ANOMALY = "ENVIRONMENT_ANOMALY"  # 环境参数异常
    POWER_CYCLE_ANOMALY = "POWER_CYCLE_ANOMALY"  # 停机频率异常
    ERROR_CODE_CLUSTER = "ERROR_CODE_CLUSTER"    # 错误码聚集异常


@dataclass
class DeviceLogEntry:
    """设备日志条目

    Attributes:
        device_id: 设备ID
        timestamp: 日志时间戳
        alert_count: 告警次数
        component_hours: 部件使用时长（小时）
        temperature: 环境温度（摄氏度）
        humidity: 环境湿度（百分比）
        power_status: 电源状态（ON/OFF）
        error_codes: 错误码列表
    """
    device_id: str
    timestamp: datetime
    alert_count: int = 0
    component_hours: float = 0.0
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    power_status: str = "ON"
    error_codes: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "DeviceLogEntry":
        """从字典创建 DeviceLogEntry 实例"""
        return cls(
            device_id=data["device_id"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            alert_count=data.get("alert_count", 0),
            component_hours=data.get("component_hours", 0.0),
            temperature=data.get("temperature"),
            humidity=data.get("humidity"),
            power_status=data.get("power_status", "ON"),
            error_codes=data.get("error_codes", [])
        )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "device_id": self.device_id,
            "timestamp": self.timestamp.isoformat(),
            "alert_count": self.alert_count,
            "component_hours": self.component_hours,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "power_status": self.power_status,
            "error_codes": self.error_codes
        }


@dataclass
class DeviceInfo:
    """设备台账信息

    Attributes:
        device_id: 设备ID
        device_name: 设备名称
        device_type: 设备类型
        department: 所属科室
        maintenance_due_hours: 维护周期（小时）
    """
    device_id: str
    device_name: str
    device_type: str
    department: str
    maintenance_due_hours: float = 5000.0

    @classmethod
    def from_dict(cls, data: dict) -> "DeviceInfo":
        """从字典创建设备台账实例"""
        return cls(
            device_id=data["device_id"],
            device_name=data["device_name"],
            device_type=data["device_type"],
            department=data["department"],
            maintenance_due_hours=data.get("maintenance_due_hours", 5000.0)
        )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            "device_type": self.device_type,
            "department": self.department,
            "maintenance_due_hours": self.maintenance_due_hours
        }


@dataclass
class NearMissEvent:
    """Near-Miss事件

    Attributes:
        device_id: 设备ID
        event_type: 事件类型
        severity: 严重程度
        description: 事件描述
        raw_data: 原始数据
        timestamp: 事件发生时间
        risk_score: 风险评分（可选）
    """
    device_id: str
    event_type: EventType
    severity: EventSeverity
    description: str
    raw_data: dict
    timestamp: datetime
    risk_score: Optional[float] = None

    @classmethod
    def from_dict(cls, data: dict) -> "NearMissEvent":
        """从字典创建 NearMissEvent 实例"""
        return cls(
            device_id=data["device_id"],
            event_type=EventType(data["event_type"]),
            severity=EventSeverity(data["severity"]),
            description=data["description"],
            raw_data=data["raw_data"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            risk_score=data.get("risk_score")
        )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "device_id": self.device_id,
            "event_type": self.event_type.value,
            "severity": self.severity.value,
            "description": self.description,
            "raw_data": self.raw_data,
            "timestamp": self.timestamp.isoformat(),
            "risk_score": self.risk_score
        }


@dataclass
class RuleConfig:
    """规则配置数据类"""
    alert_frequency_threshold: int = 10
    alert_frequency_window_hours: int = 24
    component_wear_threshold_percent: float = 80.0
    temperature_min: float = 18.0
    temperature_max: float = 26.0
    humidity_min: float = 30.0
    humidity_max: float = 70.0
    power_cycle_threshold: int = 5
    power_cycle_window_hours: int = 12
    error_code_cluster_threshold: int = 3
    error_code_cluster_window_hours: int = 6