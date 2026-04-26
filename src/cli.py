"""CLI入口模块

提供命令行接口，支持多种输出格式和过滤选项。
"""

import argparse
import glob
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .log_parser import LogParser
from .models import EventSeverity, NearMissEvent
from .report_generator import HtmlReporter, NarrativeGenerator, PeriodicSummaryGenerator, StructuredReporter
from .rules_engine import NearMissRuleEngine, RulesLoader


def validate_args(args: argparse.Namespace) -> bool:
    """验证命令行参数"""
    if args.logs != "-":
        # 支持 glob 模式（如 data/*.json）
        log_files = glob.glob(args.logs)
        if not log_files:
            print(f"错误: 日志文件不存在: {args.logs}", file=sys.stderr)
            return False
    if args.rules and not Path(args.rules).exists():
        print(f"错误: 规则配置文件不存在: {args.rules}", file=sys.stderr)
        return False
    if args.format not in ["text", "json", "html"]:
        print(f"错误: 不支持的输出格式: {args.format}", file=sys.stderr)
        return False
    return True


def run_detection(args: argparse.Namespace) -> tuple:
    """执行Near-Miss检测流程"""
    loader = RulesLoader()

    default_rules_path = Path(__file__).parent.parent / "data" / "default_rules.yaml"
    rules_path = args.rules if args.rules else str(default_rules_path)

    if Path(rules_path).exists():
        config = loader.load_from_yaml(rules_path)
    else:
        from .models import RuleConfig
        config = RuleConfig()

    parser = LogParser()
    all_logs = []

    if args.logs == "-":
        all_logs = parser.parse_stream(sys.stdin)
    else:
        # 支持 glob 模式，批量处理多文件
        log_files = glob.glob(args.logs)
        for log_file in sorted(log_files):
            file_logs = parser.parse_file(log_file)
            all_logs.extend(file_logs)
            if parser.get_parse_errors():
                for err in parser.get_parse_errors():
                    print(f"警告 [{log_file}]: {err}", file=sys.stderr)
                parser.parse_errors = []  # 重置以便下一个文件

    if parser.get_parse_errors():
        for err in parser.get_parse_errors():
            print(f"警告: {err}", file=sys.stderr)

    device_info_map = None
    if hasattr(args, 'device_registry') and args.device_registry:
        import yaml
        registry_path = args.device_registry
        if Path(registry_path).exists():
            with open(registry_path, "r", encoding="utf-8") as f:
                registry_data = yaml.safe_load(f)
            device_info_map = {}
            for item in registry_data.get("devices", []):
                from .models import DeviceInfo
                device_info_map[item["device_id"]] = DeviceInfo.from_dict(item)

    engine = NearMissRuleEngine(config)
    events = engine.process_logs(all_logs, device_info_map)

    if args.device_filter:
        import re
        pattern = re.compile(args.device_filter)
        events = [e for e in events if pattern.search(e.device_id)]

    if args.severity_filter:
        severity_filters = [EventSeverity(s.upper()) for s in args.severity_filter.split(",")]
        events = [e for e in events if e.severity in severity_filters]

    if args.since:
        since_dt = datetime.fromisoformat(args.since)
        events = [e for e in events if e.timestamp >= since_dt]

    if args.until:
        until_dt = datetime.fromisoformat(args.until)
        events = [e for e in events if e.timestamp <= until_dt]

    return events, device_info_map


def handle_output(args: argparse.Namespace, events: List[NearMissEvent], device_info_map: Optional[dict] = None):
    """处理输出"""
    device_name_map = None
    if device_info_map:
        device_name_map = {dev.device_id: dev.device_name for dev in device_info_map.values()}

    # 如果指定了 --summary 参数，生成周期性摘要
    if hasattr(args, 'summary') and args.summary:
        summary_gen = PeriodicSummaryGenerator()
        output = summary_gen.generate_periodic_summary(events, args.summary, device_info_map)
        if hasattr(args, 'output') and args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output)
        return

    if args.format == "text":
        generator = NarrativeGenerator()
        output = generator.format_as_plaintext(events, device_name_map)
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output)
    elif args.format == "json":
        reporter = StructuredReporter()
        report = reporter.generate_json_report(events, device_name_map)
        json_str = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            Path(args.output).write_text(json_str, encoding="utf-8")
        else:
            print(json_str)
    elif args.format == "html":
        reporter = HtmlReporter(template_dir=str(Path(__file__).parent.parent / "templates"))
        html = reporter.render_report(events, "equipment_dashboard.html", device_name_map)
        if args.output:
            reporter.save_report(html, args.output)
        else:
            print(html)


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        description="设备Near-Miss自述报告系统 - 将设备日志转化为Near-Miss预警报告",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("--logs", type=str, required=True, help="设备日志文件路径(JSON格式)，使用'-'从标准输入读取")
    parser.add_argument("--rules", type=str, help="规则配置文件路径(YAML格式)")
    parser.add_argument("--device-registry", type=str, help="设备台账文件路径(YAML格式)")
    parser.add_argument("--output", type=str, help="输出文件路径，不指定则输出到标准输出")
    parser.add_argument("--format", type=str, choices=["text", "json", "html"], default="text", help="输出格式 (默认: text)")
    parser.add_argument("--device-filter", type=str, help="设备ID过滤（支持正则表达式）")
    parser.add_argument("--severity-filter", type=str, help="严重程度过滤（逗号分隔，如'CRITICAL,WARNING'）")
    parser.add_argument("--since", type=str, help="起始时间（ISO格式，如'2026-04-26T00:00:00'）")
    parser.add_argument("--until", type=str, help="结束时间（ISO格式，如'2026-04-26T23:59:59'）")
    parser.add_argument("--summary", type=str, choices=["daily", "weekly"], help="生成周期性摘要报告（daily=过去24小时，weekly=过去7天）")

    args = parser.parse_args()

    if not validate_args(args):
        sys.exit(1)

    try:
        events, device_info_map = run_detection(args)
        handle_output(args, events, device_info_map)
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()