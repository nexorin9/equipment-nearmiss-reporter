"""Near-Miss规则引擎

实现各类异常检测器：告警频率、部件寿命、环境参数、停机频率、错误码聚集。
"""

from dataclasses import asdict
from datetime import datetime, timedelta
from typing import List, Optional

import yaml

from .models import (
    DeviceInfo,
    DeviceLogEntry,
    EventSeverity,
    EventType,
    NearMissEvent,
    RuleConfig,
)


class RulesLoader:
    """规则配置加载器"""

    def __init__(self):
        self.config: Optional[RuleConfig] = None

    @staticmethod
    def get_default_config() -> RuleConfig:
        """返回默认规则配置（使用类默认值）"""
        return RuleConfig()

    def load_from_yaml(self, filepath: str) -> RuleConfig:
        """从YAML文件加载规则配置"""
        with open(filepath, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        self.config = self._parse_config(data)
        return self.config

    def load_with_defaults(self, default_path: str, custom_path: str) -> RuleConfig:
        """从默认规则和自定义规则合并加载配置

        自定义规则只覆盖指定的字段，未指定的字段使用默认规则的值。

        Args:
            default_path: 默认规则配置文件路径
            custom_path: 自定义规则配置文件路径

        Returns:
            合并后的 RuleConfig
        """
        # 加载默认规则
        with open(default_path, "r", encoding="utf-8") as f:
            default_data = yaml.safe_load(f)
        default_config = self._parse_config(default_data)

        # 加载自定义规则
        with open(custom_path, "r", encoding="utf-8") as f:
            custom_data = yaml.safe_load(f)

        # 合并配置：自定义规则覆盖默认规则
        merged_config = self._merge_configs(default_config, custom_data)
        self.config = merged_config
        return merged_config

    def _merge_configs(self, default: RuleConfig, custom_data: dict) -> RuleConfig:
        """合并默认配置和自定义配置

        自定义配置只覆盖指定的字段，未指定的字段使用默认值。

        Args:
            default: 默认 RuleConfig
            custom_data: 自定义规则字典（部分字段）

        Returns:
            合并后的 RuleConfig
        """
        alert_cfg = custom_data.get("alert_frequency", {})
        component_cfg = custom_data.get("component_wear", {})
        env_cfg = custom_data.get("environment", {})
        power_cfg = custom_data.get("power_cycle", {})
        error_cfg = custom_data.get("error_code_cluster", {})

        return RuleConfig(
            alert_frequency_threshold=alert_cfg.get("threshold", default.alert_frequency_threshold),
            alert_frequency_window_hours=alert_cfg.get("window_hours", default.alert_frequency_window_hours),
            component_wear_threshold_percent=component_cfg.get("threshold_percent", default.component_wear_threshold_percent),
            temperature_min=env_cfg.get("temperature_min", default.temperature_min),
            temperature_max=env_cfg.get("temperature_max", default.temperature_max),
            humidity_min=env_cfg.get("humidity_min", default.humidity_min),
            humidity_max=env_cfg.get("humidity_max", default.humidity_max),
            power_cycle_threshold=power_cfg.get("threshold", default.power_cycle_threshold),
            power_cycle_window_hours=power_cfg.get("window_hours", default.power_cycle_window_hours),
            error_code_cluster_threshold=error_cfg.get("threshold", default.error_code_cluster_threshold),
            error_code_cluster_window_hours=error_cfg.get("window_hours", default.error_code_cluster_window_hours),
        )

    def _parse_config(self, data: dict) -> RuleConfig:
        """解析YAML数据为RuleConfig"""
        alert_cfg = data.get("alert_frequency", {})
        component_cfg = data.get("component_wear", {})
        env_cfg = data.get("environment", {})
        power_cfg = data.get("power_cycle", {})
        error_cfg = data.get("error_code_cluster", {})

        return RuleConfig(
            alert_frequency_threshold=alert_cfg.get("threshold", 10),
            alert_frequency_window_hours=alert_cfg.get("window_hours", 24),
            component_wear_threshold_percent=component_cfg.get("threshold_percent", 80.0),
            temperature_min=env_cfg.get("temperature_min", 18.0),
            temperature_max=env_cfg.get("temperature_max", 26.0),
            humidity_min=env_cfg.get("humidity_min", 30.0),
            humidity_max=env_cfg.get("humidity_max", 70.0),
            power_cycle_threshold=power_cfg.get("threshold", 5),
            power_cycle_window_hours=power_cfg.get("window_hours", 12),
            error_code_cluster_threshold=error_cfg.get("threshold", 3),
            error_code_cluster_window_hours=error_cfg.get("window_hours", 6),
        )

    def validate_rules(self, config: RuleConfig) -> bool:
        """验证规则合法性"""
        if config.alert_frequency_threshold <= 0:
            return False
        if config.component_wear_threshold_percent <= 0 or config.component_wear_threshold_percent > 100:
            return False
        if config.temperature_min >= config.temperature_max:
            return False
        if config.humidity_min >= config.humidity_max:
            return False
        if config.power_cycle_threshold <= 0:
            return False
        if config.error_code_cluster_threshold <= 0:
            return False
        return True


class AlertFrequencyDetector:
    """告警频率异常检测器"""

    def __init__(self, config: RuleConfig):
        self.config = config

    def detect(self, logs: List[DeviceLogEntry], device_id: str) -> List[NearMissEvent]:
        """检测告警频率异常（滑动窗口计数）"""
        events = []
        window_hours = self.config.alert_frequency_window_hours
        threshold = self.get_threshold_from_config()

        device_logs = [l for l in logs if l.device_id == device_id]
        device_logs.sort(key=lambda x: x.timestamp)

        for i, log in enumerate(device_logs):
            window_start = log.timestamp - timedelta(hours=window_hours)
            window_logs = [l for l in device_logs if window_start <= l.timestamp <= log.timestamp]
            total_alerts = sum(l.alert_count for l in window_logs)

            if total_alerts >= threshold:
                existing = any(
                    e.device_id == device_id
                    and e.event_type == EventType.ALERT_FREQUENCY
                    and abs((e.timestamp - log.timestamp).total_seconds()) < 60
                    for e in events
                )
                if not existing:
                    events.append(self.generate_event(log, total_alerts, window_logs))
        return events

    def get_threshold_from_config(self) -> int:
        """从配置中获取告警频率阈值"""
        return self.config.alert_frequency_threshold

    def generate_event(self, log: DeviceLogEntry, total_alerts: int, window_logs: List[DeviceLogEntry]) -> NearMissEvent:
        """生成告警频率异常事件"""
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.ALERT_FREQUENCY,
            severity=EventSeverity.WARNING,
            description=f"在过去{self.config.alert_frequency_window_hours}小时内，设备告警次数达{total_alerts}次（阈值：{self.config.alert_frequency_threshold}）",
            raw_data={"alert_count": total_alerts, "window_hours": self.config.alert_frequency_window_hours, "threshold": self.config.alert_frequency_threshold, "log_count": len(window_logs)},
            timestamp=log.timestamp,
        )


class ComponentWearDetector:
    """部件寿命异常检测器"""

    def __init__(self, config: RuleConfig):
        self.config = config

    def detect(self, logs: List[DeviceLogEntry], device_id: str, device_info: Optional[DeviceInfo] = None) -> List[NearMissEvent]:
        """检测部件使用时长是否超过维护阈值"""
        events = []
        threshold_percent = self.config.component_wear_threshold_percent

        device_logs = [l for l in logs if l.device_id == device_id]
        if not device_logs:
            return events

        latest_log = max(device_logs, key=lambda x: x.timestamp)
        maintenance_due_hours = device_info.maintenance_due_hours if device_info else 5000.0
        wear_percentage = self.calculate_wear_percentage(latest_log, maintenance_due_hours)

        if wear_percentage >= threshold_percent:
            events.append(self.generate_event(latest_log, wear_percentage, maintenance_due_hours))
        return events

    def calculate_wear_percentage(self, log: DeviceLogEntry, maintenance_due_hours: float) -> float:
        """计算部件磨损百分比"""
        return (log.component_hours / maintenance_due_hours) * 100

    def generate_event(self, log: DeviceLogEntry, wear_percentage: float, maintenance_due_hours: float) -> NearMissEvent:
        """生成部件寿命异常事件"""
        severity = EventSeverity.CRITICAL if wear_percentage >= 100 else EventSeverity.WARNING
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.COMPONENT_WEAR,
            severity=severity,
            description=f"部件使用时长已达{log.component_hours:.1f}小时，占维护周期{wear_percentage:.1f}%（阈值：{self.config.component_wear_threshold_percent}%）",
            raw_data={"component_hours": log.component_hours, "maintenance_due_hours": maintenance_due_hours, "wear_percentage": wear_percentage, "threshold_percent": self.config.component_wear_threshold_percent},
            timestamp=log.timestamp,
        )


class EnvironmentAnomalyDetector:
    """环境参数异常检测器"""

    def __init__(self, config: RuleConfig):
        self.config = config

    def detect(self, logs: List[DeviceLogEntry], device_id: str) -> List[NearMissEvent]:
        """检测温湿度是否偏离标准值"""
        events = []
        device_logs = [l for l in logs if l.device_id == device_id]

        for log in device_logs:
            if log.temperature is not None:
                if log.temperature < self.config.temperature_min or log.temperature > self.config.temperature_max:
                    events.append(self._generate_temperature_event(log))
            if log.humidity is not None:
                if log.humidity < self.config.humidity_min or log.humidity > self.config.humidity_max:
                    events.append(self._generate_humidity_event(log))
        return events

    def calculate_deviation(self, value: float, min_val: float, max_val: float) -> float:
        """计算偏离值（上下限检测）

        Args:
            value: 当前测量值
            min_val: 标准范围下限
            max_val: 标准范围上限

        Returns:
            偏离值（正值表示高于上限，负值表示低于下限）
        """
        if value < min_val:
            return min_val - value
        elif value > max_val:
            return value - max_val
        return 0.0

    def _generate_temperature_event(self, log: DeviceLogEntry) -> NearMissEvent:
        """生成温度异常事件"""
        deviation = self.calculate_deviation(
            log.temperature, self.config.temperature_min, self.config.temperature_max
        )
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.ENVIRONMENT_ANOMALY,
            severity=EventSeverity.WARNING,
            description=f"环境温度{log.temperature}°C偏离标准范围[{self.config.temperature_min}-{self.config.temperature_max}]°C，偏差{deviation:.1f}°C",
            raw_data={"temperature": log.temperature, "temp_min": self.config.temperature_min, "temp_max": self.config.temperature_max, "deviation": deviation},
            timestamp=log.timestamp,
        )

    def _generate_humidity_event(self, log: DeviceLogEntry) -> NearMissEvent:
        """生成湿度异常事件"""
        deviation = self.calculate_deviation(
            log.humidity, self.config.humidity_min, self.config.humidity_max
        )
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.ENVIRONMENT_ANOMALY,
            severity=EventSeverity.WARNING,
            description=f"环境湿度{log.humidity}%偏离标准范围[{self.config.humidity_min}-{self.config.humidity_max}]%，偏差{deviation:.1f}%",
            raw_data={"humidity": log.humidity, "humidity_min": self.config.humidity_min, "humidity_max": self.config.humidity_max, "deviation": deviation},
            timestamp=log.timestamp,
        )


class PowerCycleDetector:
    """停机频率异常检测器"""

    def __init__(self, config: RuleConfig):
        self.config = config

    def detect(self, logs: List[DeviceLogEntry], device_id: str) -> List[NearMissEvent]:
        """检测设备开关机次数是否异常

        通过滑动窗口统计时间窗口内的开关机次数（ON/OFF切换算一次完整cycle），
        当cycle_count >= threshold时触发告警。
        """
        events = []
        device_logs = [l for l in logs if l.device_id == device_id]
        device_logs.sort(key=lambda x: x.timestamp)

        window_hours = self.config.power_cycle_window_hours
        threshold = self.config.power_cycle_threshold

        if len(device_logs) < 2:
            return events

        for i in range(len(device_logs)):
            current = device_logs[i]
            # 统计从当前时间点往前window_hours内的开关机次数
            window_start = current.timestamp - timedelta(hours=window_hours)
            window_logs = [l for l in device_logs if window_start <= l.timestamp <= current.timestamp]

            if len(window_logs) < 2:
                continue

            # 计算窗口内相邻日志间发生的ON/OFF切换次数
            cycle_count = 0
            prev_status = window_logs[0].power_status
            for j in range(1, len(window_logs)):
                curr_status = window_logs[j].power_status
                # ON->OFF 或 OFF->ON 算一次切换
                if prev_status != curr_status:
                    cycle_count += 1
                prev_status = curr_status

            if cycle_count >= threshold:
                # 避免重复告警（60秒内相同设备相同阈值只告警一次）
                existing = any(
                    e.device_id == device_id
                    and e.event_type == EventType.POWER_CYCLE_ANOMALY
                    and abs((e.timestamp - current.timestamp).total_seconds()) < 60
                    for e in events
                )
                if not existing:
                    events.append(self._generate_event(current, cycle_count))

        return events

    def _generate_event(self, log: DeviceLogEntry, cycle_count: int) -> NearMissEvent:
        """生成停机频率异常事件"""
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.POWER_CYCLE_ANOMALY,
            severity=EventSeverity.WARNING,
            description=f"设备在短时间窗口内开关机{cycle_count}次，可能指示电源问题或人为干预（阈值：{self.config.power_cycle_threshold}次）",
            raw_data={"power_cycle_count": cycle_count, "window_hours": self.config.power_cycle_window_hours, "threshold": self.config.power_cycle_threshold},
            timestamp=log.timestamp,
        )


class ErrorCodeClusterDetector:
    """错误码聚集异常检测器"""

    def __init__(self, config: RuleConfig):
        self.config = config

    def detect(self, logs: List[DeviceLogEntry], device_id: str) -> List[NearMissEvent]:
        """检测错误码种类是否异常增多"""
        events = []
        device_logs = [l for l in logs if l.device_id == device_id]
        device_logs.sort(key=lambda x: x.timestamp)

        window_hours = self.config.error_code_cluster_window_hours
        threshold = self.config.error_code_cluster_threshold

        for i, log in enumerate(device_logs):
            if not log.error_codes:
                continue
            window_start = log.timestamp - timedelta(hours=window_hours)
            window_logs = [l for l in device_logs if window_start <= l.timestamp <= log.timestamp]
            unique_error_codes = set()
            for l in window_logs:
                unique_error_codes.update(l.error_codes)
            if len(unique_error_codes) >= threshold:
                events.append(self._generate_event(log, len(unique_error_codes), unique_error_codes))
        return events

    def _generate_event(self, log: DeviceLogEntry, unique_count: int, error_codes: set) -> NearMissEvent:
        """生成错误码聚集异常事件"""
        return NearMissEvent(
            device_id=log.device_id,
            event_type=EventType.ERROR_CODE_CLUSTER,
            severity=EventSeverity.WARNING,
            description=f"短时间窗口内出现{unique_count}种不同错误码，可能指示系统性故障前兆：{', '.join(sorted(error_codes))}",
            raw_data={"unique_error_codes": list(error_codes), "unique_count": unique_count, "window_hours": self.config.error_code_cluster_window_hours, "threshold": self.config.error_code_cluster_threshold},
            timestamp=log.timestamp,
        )


class RiskScorer:
    """风险评分器

    综合考虑事件严重程度、发生频率、设备关键性计算风险评分。
    风险评分 = 严重程度权重 * 设备关键性权重
    """

    # 严重程度权重
    SEVERITY_WEIGHTS = {
        EventSeverity.CRITICAL: 3.0,
        EventSeverity.WARNING: 2.0,
        EventSeverity.INFO: 1.0,
    }

    # 设备类型关键性权重
    DEVICE_TYPE_WEIGHTS = {
        "ventilator": 2.0,       # 呼吸机 - 生命支持设备
        "anesthesia_machine": 1.5, # 麻醉机 - 手术关键设备
        "patient_monitor": 1.2,   # 监护仪 - 重要监测设备
        "infusion_pump": 1.0,     # 输液泵 - 一般设备
        "ecg_machine": 1.0,      # 心电图机 - 一般设备
    }

    # 科室关键性权重
    DEPARTMENT_WEIGHTS = {
        "ICU": 1.5,
        "手术室": 1.3,
        "急诊": 1.3,
        "内科病房": 1.0,
        "心电图室": 1.0,
    }

    def __init__(self):
        pass

    def calculate_event_risk_score(self, event: NearMissEvent, device_info: Optional[DeviceInfo] = None) -> float:
        """计算单个事件的风险评分

        Args:
            event: Near-Miss事件
            device_info: 设备台账信息（可选）

        Returns:
            风险评分（浮点数）
        """
        severity_weight = self.SEVERITY_WEIGHTS.get(event.severity, 1.0)
        device_weight = self._get_device_criticality_weight(device_info)
        return severity_weight * device_weight

    def _get_device_criticality_weight(self, device_info: Optional[DeviceInfo] = None) -> float:
        """获取设备关键性权重

        综合考虑设备类型和科室，取两者的乘积作为最终权重。
        基础权重为1.0，类型权重和科室权重在此基础上相乘。

        Args:
            device_info: 设备台账信息

        Returns:
            设备关键性权重（浮点数）
        """
        if device_info is None:
            return 1.0

        type_weight = self.DEVICE_TYPE_WEIGHTS.get(device_info.device_type, 1.0)
        dept_weight = self.DEPARTMENT_WEIGHTS.get(device_info.department, 1.0)
        return type_weight * dept_weight

    def calculate_device_risk_score(self, device_id: str, events: List[NearMissEvent]) -> float:
        """计算设备整体风险评分

        设备整体风险评分为该设备所有事件的风险评分之和。

        Args:
            device_id: 设备ID
            events: 事件列表

        Returns:
            设备整体风险评分
        """
        device_events = [e for e in events if e.device_id == device_id]
        return sum(e.risk_score for e in device_events if e.risk_score is not None)


class NearMissRuleEngine:
    """Near-Miss规则编排引擎"""

    def __init__(self, config: RuleConfig):
        self.config = config
        self.detectors = []
        self.risk_scorer = RiskScorer()
        self._register_default_detectors()

    def _register_default_detectors(self):
        """注册默认检测器"""
        self.detectors = [
            AlertFrequencyDetector(self.config),
            ComponentWearDetector(self.config),
            EnvironmentAnomalyDetector(self.config),
            PowerCycleDetector(self.config),
            ErrorCodeClusterDetector(self.config),
        ]

    def register_detector(self, detector):
        """注册自定义检测器"""
        self.detectors.append(detector)

    def process_logs(self, logs: List[DeviceLogEntry], device_info_map: Optional[dict] = None) -> List[NearMissEvent]:
        """批量处理设备日志"""
        all_events = []
        device_ids = set(log.device_id for log in logs)
        device_info_map = device_info_map or {}

        for device_id in device_ids:
            for detector in self.detectors:
                if isinstance(detector, ComponentWearDetector):
                    device_info = device_info_map.get(device_id)
                    events = detector.detect(logs, device_id, device_info)
                else:
                    events = detector.detect(logs, device_id)
                all_events.extend(events)

        # 计算并设置风险评分
        for event in all_events:
            device_info = device_info_map.get(event.device_id)
            event.risk_score = self.risk_scorer.calculate_event_risk_score(event, device_info)

        return all_events

    def filter_events(self, events: List[NearMissEvent], device_id: Optional[str] = None, since: Optional[datetime] = None, until: Optional[datetime] = None) -> List[NearMissEvent]:
        """按设备ID和时间过滤事件"""
        filtered = events
        if device_id:
            filtered = [e for e in filtered if e.device_id == device_id]
        if since:
            filtered = [e for e in filtered if e.timestamp >= since]
        if until:
            filtered = [e for e in filtered if e.timestamp <= until]
        return filtered

    def get_events_by_severity(self, events: List[NearMissEvent], severity: EventSeverity) -> List[NearMissEvent]:
        """按严重程度获取事件"""
        return [e for e in events if e.severity == severity]