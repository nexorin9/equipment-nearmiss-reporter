# 设备 Near-Miss 自述报告系统

让医疗设备主动"讲述"自身的异常信号，将沉默的设备日志转化为可操作的 Near-Miss 预警报告，推送给后勤和科室实现预防性维护。

## 项目简介

本系统从医疗设备的日志数据中自动检测 Near-Miss（险肇事件）信号，生成直观的"设备自述"报告，帮助设备科和后勤部门在故障发生前采取预防性维护措施。

### 核心功能

- **多维度异常检测**：告警频率异常、部件寿命超限、温湿度偏离、停机频率异常、错误码聚集
- **设备自述风格报告**：将冷冰冰的日志数据转化为设备"自述"口吻，便于非技术人员理解
- **多种输出格式**：纯文本、JSON 结构化报告、HTML 可视化看板
- **灵活的规则配置**：支持 YAML 自定义检测阈值
- **管道式数据处理**：支持从标准输入读取日志，兼容 jq 等管道工具

### 适用对象

- 医院设备科工程师
- 后勤保障部门
- 医疗设备运维人员
- 医院信息科

## 技术栈

- Python 3.10+
- Pandas（数据处理）
- PyYAML（规则配置）
- Jinja2（模板渲染）
- Chart.js（HTML 可视化）

## 目录结构

```
equipment-nearmiss-reporter/
├── src/
│   ├── __init__.py
│   ├── models.py          # 数据模型
│   ├── log_parser.py      # 日志解析器
│   ├── rules_engine.py    # 规则引擎与检测器
│   ├── report_generator.py # 报告生成器
│   └── cli.py             # CLI 入口
├── data/
│   ├── default_rules.yaml # 默认检测规则
│   ├── sample_logs.json   # 示例日志
│   └── device_registry.yaml # 设备台账
├── templates/
│   └── equipment_dashboard.html # HTML 看板模板
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_rules_engine.py
│   └── test_log_parser.py
├── cli.py                 # CLI 入口脚本
├── requirements.txt
├── README.md
├── LICENSE
└── buymeacoffee.png
```

## 快速开始

### 环境要求

- Python 3.10+

### 安装依赖

```bash
pip install -r requirements.txt
```

### 准备数据

1. **设备日志（JSON 格式）**：
```json
{
  "device_id": "DEVICE_001",
  "timestamp": "2026-04-26T10:00:00",
  "alert_count": 15,
  "component_hours": 8500,
  "temperature": 28.5,
  "humidity": 75,
  "power_status": "on",
  "error_codes": ["E001", "E002"]
}
```

2. **规则配置（YAML 格式）**：参考 `data/default_rules.yaml`

3. **设备台账（YAML 格式，可选）**：参考 `data/device_registry.yaml`，用于获取设备名称、类型、科室等详细信息

### 基本用法

```bash
# 文本模式
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format text

# JSON 模式
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format json --output report.json

# HTML 看板模式
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --format html --output dashboard.html
```

## CLI 完整参数

| 参数 | 必填 | 说明 |
|------|------|------|
| `--logs` | 是 | 设备日志文件路径(JSON格式)，支持 glob 模式（如 `data/*.json`）；使用 `-` 从标准输入读取 |
| `--rules` | 否 | 规则配置文件路径(YAML格式)，默认使用 `data/default_rules.yaml` |
| `--device-registry` | 否 | 设备台账文件路径(YAML格式)，用于获取设备详细信息 |
| `--format` | 否 | 输出格式：`text`（默认）/ `json` / `html` |
| `--output` | 否 | 输出文件路径，不指定则输出到标准输出 |
| `--device-filter` | 否 | 设备ID过滤（支持正则表达式，如 `DEVICE_00[1-3]`） |
| `--severity-filter` | 否 | 严重程度过滤（逗号分隔，如 `CRITICAL,WARNING`） |
| `--since` | 否 | 起始时间（ISO格式，如 `2026-04-26T00:00:00`） |
| `--until` | 否 | 结束时间（ISO格式，如 `2026-04-26T23:59:59`） |
| `--summary` | 否 | 生成周期性摘要：`daily`（过去24小时）/ `weekly`（过去7天） |

### 过滤示例

```bash
# 按设备过滤（正则匹配）
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --device-filter 'DEVICE_00[1-3]'

# 按严重程度过滤（多级别，逗号分隔，大小写不敏感）
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --severity-filter CRITICAL,WARNING

# 按时间范围过滤
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --since "2026-04-26T00:00:00" --until "2026-04-26T23:59:59"

# 组合过滤：设备 + 严重程度 + 时间
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml \
  --device-filter 'MONITOR_.*' \
  --severity-filter WARNING \
  --since "2026-04-26T00:00:00"
```

### 多文件处理

```bash
# 批量处理目录下所有日志文件（glob 模式）
python cli.py --logs "data/*.json" --rules data/default_rules.yaml --format text

# 手动指定多个文件（支持通配符展开）
python cli.py --logs "data/sample_logs.json data/batch_test_report.json" --rules data/default_rules.yaml --format json --output combined_report.json
```

### 管道输入模式

```bash
# 从标准输入读取日志
cat data/sample_logs.json | python cli.py --rules data/default_rules.yaml --format text

# 与 jq 配合：先过滤特定设备，再生成报告
jq '.[] | select(.device_id | startswith("MONITOR"))' data/sample_logs.json | \
  python cli.py --logs - --rules data/default_rules.yaml --format html --output monitor_report.html

# 与 jq 配合：过滤时间范围 + 设备类型
cat data/sample_logs.json | jq '.[] | select(.timestamp >= "2026-04-26T00:00:00")' | \
  python cli.py --logs - --rules data/default_rules.yaml --severity-filter WARNING

# 从其他系统管道获取实时日志
curl -s http://设备监控系统/api/logs | python cli.py --logs - --rules data/default_rules.yaml --format text
```

### 周期性摘要报告

```bash
# 生成每日摘要（过去24小时）
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary daily

# 生成每周摘要（过去7天）
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary weekly

# 摘要输出到文件
python cli.py --logs data/sample_logs.json --rules data/default_rules.yaml --summary daily --output daily_summary.txt
```

## 检测器说明

| 检测器 | 说明 | 阈值示例 |
|--------|------|----------|
| AlertFrequencyDetector | 告警频率异常 | 10次/小时 |
| ComponentWearDetector | 部件寿命超限 | 8000小时 |
| EnvironmentAnomalyDetector | 温湿度偏离 | 温度±5°C，湿度±15% |
| PowerCycleDetector | 停机频率异常 | 3次/10分钟 |
| ErrorCodeClusterDetector | 错误码聚集 | 5种/30分钟 |

## 自定义规则

参考 `data/custom_rules.yaml` 示例，复制后修改对应参数即可。**支持部分覆盖**：只需指定要修改的参数，未指定的参数使用默认值。

### 完整配置示例

```yaml
# 告警频率异常检测
alert_frequency:
  threshold: 8              # 告警次数阈值（窗口内超过此值则触发）
  window_hours: 24           # 统计时间窗口（小时）

# 部件寿命异常检测
component_wear:
  threshold_percent: 80.0    # 部件使用时长占维护周期的百分比阈值

# 环境参数异常检测
environment:
  temperature_min: 18.0      # 温度下限（摄氏度）
  temperature_max: 26.0      # 温度上限（摄氏度）
  humidity_min: 30.0          # 湿度下限（百分比）
  humidity_max: 70.0         # 湿度上限（百分比）

# 停机频率异常检测
power_cycle:
  threshold: 5                # 开关机次数阈值
  window_hours: 12           # 统计时间窗口（小时）

# 错误码聚集异常检测
error_code_cluster:
  threshold: 3               # 错误码种类数阈值
  window_hours: 6            # 统计时间窗口（小时）
```

### 使用自定义规则

```bash
# 使用自定义规则文件
python cli.py --logs data/sample_logs.json --rules data/custom_rules.yaml --format text
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
