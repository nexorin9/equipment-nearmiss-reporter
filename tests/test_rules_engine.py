"""单元测试：规则引擎

测试各类异常检测器的异常判定逻辑，包括告警频率、部件寿命、环境参数、停机频率、错误码聚集。
"""

from datetime import datetime, timedelta

import pytest

from src.models import (
    DeviceInfo,
    DeviceLogEntry,
    EventSeverity,
    EventType,
    NearMissEvent,
    RuleConfig,
)
from src.rules_engine import (
    AlertFrequencyDetector,
    ComponentWearDetector,
    EnvironmentAnomalyDetector,
    ErrorCodeClusterDetector,
    NearMissRuleEngine,
    PowerCycleDetector,
    RulesLoader,
)


# ==================== Fixtures ====================

@pytest.fixture
def base_config():
    """基础规则配置"""
    return RuleConfig(
        alert_frequency_threshold=10,
        alert_frequency_window_hours=24,
        component_wear_threshold_percent=80.0,
        temperature_min=18.0,
        temperature_max=26.0,
        humidity_min=30.0,
        humidity_max=70.0,
        power_cycle_threshold=5,
        power_cycle_window_hours=12,
        error_code_cluster_threshold=3,
        error_code_cluster_window_hours=6,
    )


@pytest.fixture
def device_info():
    """设备台账信息"""
    return DeviceInfo(
        device_id="DEVICE_001",
        device_name="监护仪",
        device_type="MONITOR",
        department="ICU",
        maintenance_due_hours=5000.0,
    )


def make_log(device_id, timestamp, alert_count=0, component_hours=0.0,
             temperature=None, humidity=None, power_status="ON", error_codes=None):
    """创建设备日志条目的辅助函数"""
    return DeviceLogEntry(
        device_id=device_id,
        timestamp=timestamp,
        alert_count=alert_count,
        component_hours=component_hours,
        temperature=temperature,
        humidity=humidity,
        power_status=power_status,
        error_codes=error_codes or [],
    )


# ==================== RulesLoader Tests ====================

class TestRulesLoader:
    """RulesLoader 测试"""

    def test_parse_config_defaults(self, tmp_path):
        """测试默认规则解析"""
        yaml_file = tmp_path / "default_rules.yaml"
        yaml_file.write_text("""
alert_frequency:
  threshold: 15
  window_hours: 12
component_wear:
  threshold_percent: 75.0
environment:
  temperature_min: 20.0
  temperature_max: 25.0
  humidity_min: 40.0
  humidity_max: 60.0
power_cycle:
  threshold: 3
  window_hours: 6
error_code_cluster:
  threshold: 4
  window_hours: 3
""")
        loader = RulesLoader()
        config = loader.load_from_yaml(str(yaml_file))

        assert config.alert_frequency_threshold == 15
        assert config.alert_frequency_window_hours == 12
        assert config.component_wear_threshold_percent == 75.0
        assert config.temperature_min == 20.0
        assert config.temperature_max == 25.0
        assert config.humidity_min == 40.0
        assert config.humidity_max == 60.0
        assert config.power_cycle_threshold == 3
        assert config.power_cycle_window_hours == 6
        assert config.error_code_cluster_threshold == 4
        assert config.error_code_cluster_window_hours == 3

    def test_parse_config_partial(self, tmp_path):
        """测试部分字段规则解析（未指定字段使用默认值）"""
        yaml_file = tmp_path / "partial_rules.yaml"
        yaml_file.write_text("""
alert_frequency:
  threshold: 8
""")
        loader = RulesLoader()
        config = loader.load_from_yaml(str(yaml_file))

        # 指定字段使用新值
        assert config.alert_frequency_threshold == 8
        # 未指定字段使用默认值
        assert config.alert_frequency_window_hours == 24
        assert config.component_wear_threshold_percent == 80.0
        assert config.power_cycle_threshold == 5

    def test_validate_rules_valid(self, base_config):
        """测试合法规则验证"""
        loader = RulesLoader()
        assert loader.validate_rules(base_config) is True

    def test_validate_rules_invalid_alert_threshold(self, base_config):
        """测试非法告警阈值（<=0）"""
        base_config.alert_frequency_threshold = 0
        loader = RulesLoader()
        assert loader.validate_rules(base_config) is False

    def test_validate_rules_invalid_wear_threshold(self, base_config):
        """测试非法部件寿命阈值（>100）"""
        base_config.component_wear_threshold_percent = 120.0
        loader = RulesLoader()
        assert loader.validate_rules(base_config) is False

    def test_validate_rules_invalid_temp_range(self, base_config):
        """测试非法温度范围（min >= max）"""
        base_config.temperature_min = 30.0
        base_config.temperature_max = 20.0
        loader = RulesLoader()
        assert loader.validate_rules(base_config) is False

    def test_validate_rules_invalid_humidity_range(self, base_config):
        """测试非法湿度范围（min >= max）"""
        base_config.humidity_min = 80.0
        base_config.humidity_max = 50.0
        loader = RulesLoader()
        assert loader.validate_rules(base_config) is False

    def test_get_default_config(self):
        """测试获取默认配置"""
        config = RulesLoader.get_default_config()
        assert isinstance(config, RuleConfig)
        assert config.alert_frequency_threshold == 10
        assert config.component_wear_threshold_percent == 80.0

    def test_merge_configs_partial_override(self, tmp_path):
        """测试配置合并：部分覆盖"""
        default_file = tmp_path / "default.yaml"
        custom_file = tmp_path / "custom.yaml"

        default_file.write_text("""
alert_frequency:
  threshold: 10
  window_hours: 24
component_wear:
  threshold_percent: 80.0
environment:
  temperature_min: 18.0
  temperature_max: 26.0
power_cycle:
  threshold: 5
  window_hours: 12
error_code_cluster:
  threshold: 3
  window_hours: 6
""")
        custom_file.write_text("""
alert_frequency:
  threshold: 8
""")

        loader = RulesLoader()
        config = loader.load_with_defaults(str(default_file), str(custom_file))

        # 自定义覆盖
        assert config.alert_frequency_threshold == 8
        # 默认值保留
        assert config.alert_frequency_window_hours == 24
        assert config.component_wear_threshold_percent == 80.0
        assert config.power_cycle_threshold == 5


# ==================== AlertFrequencyDetector Tests ====================

class TestAlertFrequencyDetector:
    """AlertFrequencyDetector 测试"""

    def test_detect_normal_alert_count(self, base_config):
        """测试正常告警次数（不超过阈值）"""
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=5),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 0

    def test_detect_at_threshold(self, base_config):
        """测试恰好达到阈值（>= threshold）"""
        base_config.alert_frequency_threshold = 10
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=10),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1
        assert events[0].event_type == EventType.ALERT_FREQUENCY
        assert events[0].severity == EventSeverity.WARNING

    def test_detect_exceeds_threshold(self, base_config):
        """测试超过阈值"""
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=15),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1

    def test_detect_sliding_window(self, base_config):
        """测试滑动窗口内多日志聚合告警次数"""
        base_config.alert_frequency_threshold = 10
        base_config.alert_frequency_window_hours = 24
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 24小时内多条日志，总告警次数=3+4+5=12 > 10
        logs = [
            make_log("DEVICE_001", now - timedelta(hours=23), alert_count=3),
            make_log("DEVICE_001", now - timedelta(hours=12), alert_count=4),
            make_log("DEVICE_001", now, alert_count=5),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) >= 1

    def test_detect_no_duplicate_within_60s(self, base_config):
        """测试60秒内不重复告警"""
        base_config.alert_frequency_threshold = 5
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=6),
            make_log("DEVICE_001", now + timedelta(seconds=30), alert_count=6),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 第二次告警在60秒内，应被去重
        assert len(events) == 1

    def test_generate_event(self, base_config):
        """测试事件生成内容"""
        detector = AlertFrequencyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        log = make_log("DEVICE_001", now, alert_count=15)
        window_logs = [log]
        event = detector.generate_event(log, 15, window_logs)

        assert event.device_id == "DEVICE_001"
        assert event.event_type == EventType.ALERT_FREQUENCY
        assert "15" in event.description
        assert "10" in event.description  # 阈值


# ==================== ComponentWearDetector Tests ====================

class TestComponentWearDetector:
    """ComponentWearDetector 测试"""

    def test_detect_normal_wear(self, base_config, device_info):
        """测试正常磨损（低于阈值）"""
        detector = ComponentWearDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 3000/5000 = 60% < 80%
        logs = [make_log("DEVICE_001", now, component_hours=3000.0)]
        events = detector.detect(logs, "DEVICE_001", device_info)
        assert len(events) == 0

    def test_detect_at_threshold(self, base_config, device_info):
        """测试恰好达到阈值（>= threshold）"""
        base_config.component_wear_threshold_percent = 80.0
        detector = ComponentWearDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 4000/5000 = 80%
        logs = [make_log("DEVICE_001", now, component_hours=4000.0)]
        events = detector.detect(logs, "DEVICE_001", device_info)
        assert len(events) == 1
        assert events[0].severity == EventSeverity.WARNING

    def test_detect_exceeds_threshold(self, base_config, device_info):
        """测试超过阈值"""
        detector = ComponentWearDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 4500/5000 = 90% > 80%
        logs = [make_log("DEVICE_001", now, component_hours=4500.0)]
        events = detector.detect(logs, "DEVICE_001", device_info)
        assert len(events) == 1

    def test_detect_critical_when_100_percent(self, base_config, device_info):
        """测试超过100%时严重程度为CRITICAL"""
        detector = ComponentWearDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 5500/5000 = 110% > 100%
        logs = [make_log("DEVICE_001", now, component_hours=5500.0)]
        events = detector.detect(logs, "DEVICE_001", device_info)
        assert len(events) == 1
        assert events[0].severity == EventSeverity.CRITICAL

    def test_detect_no_device_info_uses_default(self, base_config):
        """测试无设备台账时使用默认维护周期"""
        detector = ComponentWearDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 4500/5000(default) = 90% > 80%
        logs = [make_log("DEVICE_001", now, component_hours=4500.0)]
        events = detector.detect(logs, "DEVICE_001", None)
        assert len(events) == 1

    def test_calculate_wear_percentage(self, base_config, device_info):
        """测试磨损百分比计算"""
        detector = ComponentWearDetector(base_config)
        log = make_log("DEVICE_001", datetime.now(), component_hours=4000.0)
        pct = detector.calculate_wear_percentage(log, 5000.0)
        assert pct == 80.0


# ==================== EnvironmentAnomalyDetector Tests ====================

class TestEnvironmentAnomalyDetector:
    """EnvironmentAnomalyDetector 测试"""

    def test_detect_normal_temperature(self, base_config):
        """测试正常温度范围"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, temperature=22.0)]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 0

    def test_detect_low_temperature(self, base_config):
        """测试低温异常"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, temperature=15.0)]  # < 18.0
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1
        assert events[0].event_type == EventType.ENVIRONMENT_ANOMALY
        assert "15" in events[0].description

    def test_detect_high_temperature(self, base_config):
        """测试高温异常"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, temperature=30.0)]  # > 26.0
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1
        assert events[0].event_type == EventType.ENVIRONMENT_ANOMALY
        assert "30" in events[0].description

    def test_detect_normal_humidity(self, base_config):
        """测试正常湿度范围"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, humidity=50.0)]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 0

    def test_detect_low_humidity(self, base_config):
        """测试低湿度异常"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, humidity=20.0)]  # < 30.0
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1
        assert events[0].event_type == EventType.ENVIRONMENT_ANOMALY
        assert "20" in events[0].description

    def test_detect_high_humidity(self, base_config):
        """测试高湿度异常"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, humidity=80.0)]  # > 70.0
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 1
        assert events[0].event_type == EventType.ENVIRONMENT_ANOMALY
        assert "80" in events[0].description

    def test_detect_both_temp_and_humidity_anomaly(self, base_config):
        """测试同时存在温湿度异常"""
        detector = EnvironmentAnomalyDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, temperature=15.0, humidity=20.0)]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 2  # 温度和湿度各一个事件

    def test_calculate_deviation_below_min(self, base_config):
        """测试偏离值计算：低于下限"""
        detector = EnvironmentAnomalyDetector(base_config)
        dev = detector.calculate_deviation(15.0, 18.0, 26.0)
        assert dev == 3.0

    def test_calculate_deviation_above_max(self, base_config):
        """测试偏离值计算：高于上限"""
        detector = EnvironmentAnomalyDetector(base_config)
        dev = detector.calculate_deviation(30.0, 18.0, 26.0)
        assert dev == 4.0

    def test_calculate_deviation_within_range(self, base_config):
        """测试偏离值计算：在范围内"""
        detector = EnvironmentAnomalyDetector(base_config)
        dev = detector.calculate_deviation(22.0, 18.0, 26.0)
        assert dev == 0.0


# ==================== PowerCycleDetector Tests ====================

class TestPowerCycleDetector:
    """PowerCycleDetector 测试"""

    def test_detect_normal_power_cycles(self, base_config):
        """测试正常开关机次数"""
        detector = PowerCycleDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        # 少量正常的 ON/OFF 切换
        logs = [
            make_log("DEVICE_001", now - timedelta(hours=5), power_status="ON"),
            make_log("DEVICE_001", now - timedelta(hours=4), power_status="OFF"),
            make_log("DEVICE_001", now - timedelta(hours=3), power_status="ON"),
            make_log("DEVICE_001", now, power_status="ON"),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 切换次数: ON->OFF->ON = 2次，< threshold 5
        assert len(events) == 0

    def test_detect_at_threshold(self, base_config):
        """测试恰好达到阈值"""
        base_config.power_cycle_threshold = 5
        detector = PowerCycleDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now - timedelta(hours=11), power_status="ON"),
            make_log("DEVICE_001", now - timedelta(hours=10), power_status="OFF"),
            make_log("DEVICE_001", now - timedelta(hours=9), power_status="ON"),
            make_log("DEVICE_001", now - timedelta(hours=8), power_status="OFF"),
            make_log("DEVICE_001", now - timedelta(hours=7), power_status="ON"),
            make_log("DEVICE_001", now, power_status="OFF"),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 5次切换 >= threshold 5
        assert len(events) >= 1
        assert events[0].event_type == EventType.POWER_CYCLE_ANOMALY

    def test_detect_exceeds_threshold(self, base_config):
        """测试超过阈值"""
        base_config.power_cycle_threshold = 3
        detector = PowerCycleDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now - timedelta(hours=5), power_status="ON"),
            make_log("DEVICE_001", now - timedelta(hours=4), power_status="OFF"),
            make_log("DEVICE_001", now - timedelta(hours=3), power_status="ON"),
            make_log("DEVICE_001", now - timedelta(hours=2), power_status="OFF"),
            make_log("DEVICE_001", now, power_status="ON"),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) >= 1

    def test_detect_insufficient_logs(self, base_config):
        """测试日志不足时（<2条）不检测"""
        detector = PowerCycleDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, power_status="ON")]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 0

    def test_generate_event(self, base_config):
        """测试事件生成"""
        detector = PowerCycleDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        log = make_log("DEVICE_001", now, power_status="OFF")
        event = detector._generate_event(log, 6)
        assert event.device_id == "DEVICE_001"
        assert event.event_type == EventType.POWER_CYCLE_ANOMALY
        assert "6" in event.description


# ==================== ErrorCodeClusterDetector Tests ====================

class TestErrorCodeClusterDetector:
    """ErrorCodeClusterDetector 测试"""

    def test_detect_normal_error_codes(self, base_config):
        """测试正常错误码种类"""
        detector = ErrorCodeClusterDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, error_codes=["E001"]),
            make_log("DEVICE_001", now - timedelta(hours=1), error_codes=["E001"]),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 只有1种错误码 < threshold 3
        assert len(events) == 0

    def test_detect_at_threshold(self, base_config):
        """测试恰好达到阈值"""
        base_config.error_code_cluster_threshold = 3
        detector = ErrorCodeClusterDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, error_codes=["E001", "E002"]),
            make_log("DEVICE_001", now - timedelta(hours=1), error_codes=["E003"]),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 3种错误码 >= threshold 3
        assert len(events) == 1

    def test_detect_exceeds_threshold(self, base_config):
        """测试超过阈值"""
        detector = ErrorCodeClusterDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, error_codes=["E001", "E002", "E003", "E004"]),
        ]
        events = detector.detect(logs, "DEVICE_001")
        # 4种错误码 > threshold 3
        assert len(events) == 1

    def test_detect_no_error_codes(self, base_config):
        """测试无错误码日志被跳过"""
        detector = ErrorCodeClusterDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now),
            make_log("DEVICE_001", now - timedelta(hours=1)),
        ]
        events = detector.detect(logs, "DEVICE_001")
        assert len(events) == 0

    def test_generate_event(self, base_config):
        """测试事件生成"""
        detector = ErrorCodeClusterDetector(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        log = make_log("DEVICE_001", now, error_codes=["E001", "E002", "E003"])
        event = detector._generate_event(log, 3, {"E001", "E002", "E003"})
        assert event.device_id == "DEVICE_001"
        assert event.event_type == EventType.ERROR_CODE_CLUSTER
        assert "3" in event.description


# ==================== NearMissRuleEngine Tests ====================

class TestNearMissRuleEngine:
    """NearMissRuleEngine 测试"""

    def test_process_logs_single_device(self, base_config):
        """测试单设备批量处理"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=15),
            make_log("DEVICE_001", now, temperature=30.0),
            make_log("DEVICE_001", now, humidity=20.0),
        ]
        events = engine.process_logs(logs)
        assert len(events) >= 3  # 告警频率+温度+湿度

    def test_process_logs_multiple_devices(self, base_config):
        """测试多设备处理"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [
            make_log("DEVICE_001", now, alert_count=15),
            make_log("DEVICE_002", now, alert_count=12),
        ]
        events = engine.process_logs(logs)
        device_ids = set(e.device_id for e in events)
        assert "DEVICE_001" in device_ids
        assert "DEVICE_002" in device_ids

    def test_process_logs_with_device_info(self, base_config):
        """测试带设备台账的处理"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now, component_hours=4500.0)]
        device_info_map = {
            "DEVICE_001": DeviceInfo(
                device_id="DEVICE_001",
                device_name="监护仪",
                device_type="MONITOR",
                department="ICU",
                maintenance_due_hours=5000.0,
            )
        }
        events = engine.process_logs(logs, device_info_map)
        assert len(events) >= 1
        component_events = [e for e in events if e.event_type == EventType.COMPONENT_WEAR]
        assert len(component_events) == 1

    def test_filter_events_by_device_id(self, base_config):
        """测试按设备ID过滤"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        events = [
            NearMissEvent(
                device_id="DEVICE_001",
                event_type=EventType.ALERT_FREQUENCY,
                severity=EventSeverity.WARNING,
                description="test",
                raw_data={},
                timestamp=now,
            ),
            NearMissEvent(
                device_id="DEVICE_002",
                event_type=EventType.ALERT_FREQUENCY,
                severity=EventSeverity.WARNING,
                description="test",
                raw_data={},
                timestamp=now,
            ),
        ]
        filtered = engine.filter_events(events, device_id="DEVICE_001")
        assert len(filtered) == 1
        assert filtered[0].device_id == "DEVICE_001"

    def test_filter_events_by_time_range(self, base_config):
        """测试按时间范围过滤"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        events = [
            NearMissEvent(
                device_id="DEVICE_001",
                event_type=EventType.ALERT_FREQUENCY,
                severity=EventSeverity.WARNING,
                description="test",
                raw_data={},
                timestamp=datetime(2026, 4, 26, 10, 0, 0),
            ),
            NearMissEvent(
                device_id="DEVICE_001",
                event_type=EventType.ALERT_FREQUENCY,
                severity=EventSeverity.WARNING,
                description="test",
                raw_data={},
                timestamp=datetime(2026, 4, 26, 14, 0, 0),
            ),
        ]
        since = datetime(2026, 4, 26, 12, 0, 0)
        until = datetime(2026, 4, 26, 16, 0, 0)
        filtered = engine.filter_events(events, since=since, until=until)
        assert len(filtered) == 1

    def test_filter_events_by_severity(self, base_config):
        """测试按严重程度过滤"""
        engine = NearMissRuleEngine(base_config)
        now = datetime(2026, 4, 26, 12, 0, 0)
        events = [
            NearMissEvent(
                device_id="DEVICE_001",
                event_type=EventType.ALERT_FREQUENCY,
                severity=EventSeverity.WARNING,
                description="test",
                raw_data={},
                timestamp=now,
            ),
            NearMissEvent(
                device_id="DEVICE_001",
                event_type=EventType.COMPONENT_WEAR,
                severity=EventSeverity.CRITICAL,
                description="test",
                raw_data={},
                timestamp=now,
            ),
        ]
        critical = engine.get_events_by_severity(events, EventSeverity.CRITICAL)
        assert len(critical) == 1
        assert critical[0].severity == EventSeverity.CRITICAL

    def test_register_custom_detector(self, base_config):
        """测试注册自定义检测器"""
        engine = NearMissRuleEngine(base_config)

        class DummyDetector:
            def detect(self, logs, device_id):
                return [
                    NearMissEvent(
                        device_id=device_id,
                        event_type=EventType.ALERT_FREQUENCY,
                        severity=EventSeverity.INFO,
                        description="dummy",
                        raw_data={},
                        timestamp=datetime.now(),
                    )
                ]

        engine.register_detector(DummyDetector())
        now = datetime(2026, 4, 26, 12, 0, 0)
        logs = [make_log("DEVICE_001", now)]
        events = engine.process_logs(logs)
        # 应包含自定义检测器的事件
        assert any(e.description == "dummy" for e in events)
