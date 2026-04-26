"""报告生成器

实现设备自述文本生成器、结构化报告生成器、HTML报告生成器。
"""

from datetime import datetime
from typing import List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import EventSeverity, EventType, NearMissEvent


class NarrativeGenerator:
    """设备自述文本生成器"""

    def __init__(self):
        self._narrative_templates = {
            EventType.ALERT_FREQUENCY: "我最近的告警次数异常增多，短时间内收到了大量告警，请关注是否存在隐患。",
            EventType.COMPONENT_WEAR: "我的部件使用时长已经接近维护周期，继续运行可能面临故障风险。",
            EventType.ENVIRONMENT_ANOMALY: "我工作所在的环境参数出现了异常，不在最佳运行范围内。",
            EventType.POWER_CYCLE_ANOMALY: "我最近开关机比较频繁，这可能意味着电源系统存在问题或存在人为干预。",
            EventType.ERROR_CODE_CLUSTER: "我记录到了多种不同的错误码集中出现，这可能是系统性故障的前兆。",
        }

    def generate_for_device(self, device_id: str, events: List[NearMissEvent]) -> str:
        """生成单设备报告"""
        if not events:
            return f"设备 {device_id} 目前状态正常，未检测到Near-Miss事件。"

        lines = [f"=== 设备 {device_id} 自述报告 ===\n"]
        severity_counts = {}
        for event in events:
            severity_counts[event.severity] = severity_counts.get(event.severity, 0) + 1

        lines.append(f"我共发生了 {len(events)} 次异常事件，其中：")
        for sev, count in severity_counts.items():
            lines.append(f"  - {sev.value}: {count} 次")

        lines.append("\n【详细自述】")
        for event in events:
            lines.append(f"\n  ● {event.timestamp.strftime('%Y-%m-%d %H:%M')}: {self._narrative_templates.get(event.event_type, '发生了未知类型事件')}")
            lines.append(f"    {event.description}")

        return "\n".join(lines)

    def generate_for_events(self, events: List[NearMissEvent]) -> str:
        """生成事件报告"""
        if not events:
            return "未检测到任何Near-Miss事件。"

        lines = ["=== Near-Miss事件汇总报告 ===\n"]
        device_events = {}
        for event in events:
            device_events.setdefault(event.device_id, []).append(event)

        for device_id, device_event_list in device_events.items():
            lines.append(f"\n{self.generate_for_device(device_id, device_event_list)}")

        return "\n".join(lines)

    def generate_summary(self, events: List[NearMissEvent]) -> str:
        """生成汇总统计"""
        if not events:
            return "在过去的时间窗口内，未检测到Near-Miss事件，设备运行正常。"

        total = len(events)
        severity_counts = {}
        type_counts = {}
        for event in events:
            severity_counts[event.severity] = severity_counts.get(event.severity, 0) + 1
            type_counts[event.event_type] = type_counts.get(event.event_type, 0) + 1

        lines = ["=== 汇总统计 ==="]
        lines.append(f"检测到 Near-Miss 事件总计：{total} 次\n")
        lines.append("【严重程度分布】")
        for sev, count in sorted(severity_counts.items(), key=lambda x: x[0].value):
            lines.append(f"  {sev.value}: {count} 次\n")
        lines.append("【事件类型分布】")
        for etype, count in sorted(type_counts.items(), key=lambda x: x[0].value):
            lines.append(f"  {etype.value}: {count} 次\n")

        return "\n".join(lines)

    def format_as_plaintext(self, events: List[NearMissEvent], device_name_map: Optional[dict] = None) -> str:
        """生成为管理员准备的纯文本格式报告"""
        lines = [
            "=" * 60,
            "设备 Near-Miss 自述报告",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60,
            "",
        ]

        if not events:
            lines.append("未检测到Near-Miss事件。")
            return "\n".join(lines)

        lines.append(self.generate_summary(events))
        lines.append("")
        lines.append("=" * 60)
        lines.append("详细事件列表")
        lines.append("=" * 60)

        for event in sorted(events, key=lambda x: x.timestamp, reverse=True):
            device_display = device_name_map.get(event.device_id, event.device_id) if device_name_map else event.device_id
            lines.append(f"\n[{event.severity.value}] {device_display}")
            lines.append(f"  时间: {event.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
            lines.append(f"  类型: {event.event_type.value}")
            lines.append(f"  说明: {event.description}")

        return "\n".join(lines)


class StructuredReporter:
    """结构化报告生成器"""

    def __init__(self):
        pass

    def generate_json_report(self, events: List[NearMissEvent], device_name_map: Optional[dict] = None) -> dict:
        """生成JSON格式报告"""
        device_events = {}
        for event in events:
            device_events.setdefault(event.device_id, []).append(event)

        severity_distribution = {}
        type_distribution = {}
        for event in events:
            severity_distribution[event.severity.value] = severity_distribution.get(event.severity.value, 0) + 1
            type_distribution[event.event_type.value] = type_distribution.get(event.event_type.value, 0) + 1

        return {
            "summary": {
                "total_events": len(events),
                "device_count": len(device_events),
                "severity_distribution": severity_distribution,
                "type_distribution": type_distribution,
                "generated_at": datetime.now().isoformat(),
            },
            "devices": {
                device_id: {
                    "device_name": device_name_map.get(device_id, device_id) if device_name_map else device_id,
                    "event_count": len(device_event_list),
                    "events": [e.to_dict() for e in device_event_list],
                }
                for device_id, device_event_list in device_events.items()
            },
        }

    def generate_csv_report(self, events: List[NearMissEvent]) -> str:
        """生成CSV格式报告"""
        lines = ["device_id,event_type,severity,description,timestamp"]
        for event in events:
            escaped_desc = event.description.replace('"', '""')
            desc_quoted = f'"{escaped_desc}"'
            lines.append(f'{event.device_id},{event.event_type.value},{event.severity.value},{desc_quoted},{event.timestamp.isoformat()}')
        return "\n".join(lines)

    def generate_summary_stats(self, events: List[NearMissEvent]) -> dict:
        """生成汇总统计数据"""
        if not events:
            return {"total_events": 0, "device_count": 0}

        severity_counts = {}
        type_counts = {}
        for event in events:
            severity_counts[event.severity.value] = severity_counts.get(event.severity.value, 0) + 1
            type_counts[event.event_type.value] = type_counts.get(event.event_type.value, 0) + 1

        return {
            "total_events": len(events),
            "device_count": len(set(e.device_id for e in events)),
            "severity_distribution": severity_counts,
            "type_distribution": type_counts,
        }

    def rank_devices_by_risk(self, events: List[NearMissEvent]) -> List[dict]:
        """设备风险排名

        使用事件中的 risk_score 字段进行设备风险排名。
        若事件未设置 risk_score，则回退到基于严重程度的简单计分。
        """
        device_scores = {}
        for event in events:
            if event.risk_score is not None:
                # 使用 RiskScorer 计算的风险评分
                device_scores[event.device_id] = device_scores.get(event.device_id, 0) + event.risk_score
            else:
                # 回退：基于严重程度的简单计分
                severity_weight = {"CRITICAL": 3, "WARNING": 2, "INFO": 1}.get(event.severity.value, 1)
                device_scores[event.device_id] = device_scores.get(event.device_id, 0) + severity_weight

        ranked = sorted(device_scores.items(), key=lambda x: x[1], reverse=True)
        return [{"device_id": device_id, "risk_score": score, "rank": i + 1} for i, (device_id, score) in enumerate(ranked)]


class HtmlReporter:
    """HTML报告生成器"""

    def __init__(self, template_dir: str = "templates"):
        self.template_dir = template_dir
        self.env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def load_template(self, template_name: str):
        """加载Jinja2模板"""
        return self.env.get_template(template_name)

    def prepare_context(self, events: List[NearMissEvent], device_name_map: Optional[dict] = None) -> dict:
        """准备模板渲染上下文"""
        severity_counts = {"CRITICAL": 0, "WARNING": 0, "INFO": 0}
        type_counts = {"ALERT_FREQUENCY": 0, "COMPONENT_WEAR": 0, "ENVIRONMENT_ANOMALY": 0, "POWER_CYCLE_ANOMALY": 0, "ERROR_CODE_CLUSTER": 0}

        for event in events:
            severity_counts[event.severity.value] = severity_counts.get(event.severity.value, 0) + 1
            type_counts[event.event_type.value] = type_counts.get(event.event_type.value, 0) + 1

        device_events = {}
        for event in events:
            device_events.setdefault(event.device_id, []).append(event)

        ranked_devices = StructuredReporter().rank_devices_by_risk(events)

        timeline = sorted(events, key=lambda x: x.timestamp, reverse=True)[:20]

        return {
            "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "total_events": len(events),
            "device_count": len(device_events),
            "severity_counts": severity_counts,
            "type_counts": type_counts,
            "timeline": timeline,
            "device_events": device_events,
            "ranked_devices": ranked_devices,
            "device_name_map": device_name_map or {},
        }

    def render_report(self, events: List[NearMissEvent], template_name: str = "equipment_dashboard.html", device_name_map: Optional[dict] = None) -> str:
        """渲染HTML报告"""
        template = self.load_template(template_name)
        context = self.prepare_context(events, device_name_map)
        return template.render(**context)

    def save_report(self, html_content: str, output_path: str):
        """保存HTML报告到文件"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)


class PeriodicSummaryGenerator:
    """周期性摘要报告生成器

    生成过去24小时、过去7天等时间窗口的 Near-Miss 周期性摘要。
    """

    def __init__(self):
        pass

    def _filter_events_by_hours(self, events: List[NearMissEvent], hours: int) -> List[NearMissEvent]:
        """过滤指定时间窗口内的事件"""
        from datetime import timedelta
        now = datetime.now()
        cutoff = now - timedelta(hours=hours)
        return [e for e in events if e.timestamp >= cutoff]

    def _group_by_department(self, events: List[NearMissEvent], device_info_map: Optional[dict] = None) -> dict:
        """按科室分组统计"""
        dept_events = {}
        for event in events:
            dept = "未知科室"
            if device_info_map and event.device_id in device_info_map:
                dept = device_info_map[event.device_id].department
            dept_events.setdefault(dept, []).append(event)
        return dept_events

    def _group_by_device(self, events: List[NearMissEvent]) -> dict:
        """按设备分组"""
        device_events = {}
        for event in events:
            device_events.setdefault(event.device_id, []).append(event)
        return device_events

    def _calculate_stats(self, events: List[NearMissEvent]) -> dict:
        """计算统计指标"""
        severity_counts = {"CRITICAL": 0, "WARNING": 0, "INFO": 0}
        type_counts = {"ALERT_FREQUENCY": 0, "COMPONENT_WEAR": 0, "ENVIRONMENT_ANOMALY": 0, "POWER_CYCLE_ANOMALY": 0, "ERROR_CODE_CLUSTER": 0}

        for event in events:
            severity_counts[event.severity.value] = severity_counts.get(event.severity.value, 0) + 1
            type_counts[event.event_type.value] = type_counts.get(event.event_type.value, 0) + 1

        return {
            "total_events": len(events),
            "device_count": len(set(e.device_id for e in events)),
            "severity_distribution": severity_counts,
            "type_distribution": type_counts,
        }

    def generate_daily_summary(self, events: List[NearMissEvent], device_info_map: Optional[dict] = None) -> str:
        """生成过去24小时摘要报告

        Args:
            events: 所有 NearMissEvent 列表
            device_info_map: 设备台账映射

        Returns:
            格式化的摘要文本
        """
        filtered = self._filter_events_by_hours(events, 24)

        lines = [
            "=" * 60,
            "设备 Near-Miss 24小时周期性摘要",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"统计周期: 最近 24 小时",
            "=" * 60,
            "",
        ]

        if not filtered:
            lines.append("在过去24小时内，未检测到Near-Miss事件，设备运行正常。")
            return "\n".join(lines)

        stats = self._calculate_stats(filtered)
        dept_events = self._group_by_department(filtered, device_info_map)
        device_events = self._group_by_device(filtered)

        # 总体统计
        lines.append("【总体统计】")
        lines.append(f"  Near-Miss 事件总数: {stats['total_events']} 次")
        lines.append(f"  涉及设备数量: {stats['device_count']} 台")
        lines.append("")

        # 严重程度分布
        lines.append("【严重程度分布】")
        for sev, count in stats["severity_distribution"].items():
            if count > 0:
                lines.append(f"  {sev}: {count} 次")
        lines.append("")

        # 事件类型分布
        lines.append("【事件类型分布】")
        for etype, count in stats["type_distribution"].items():
            if count > 0:
                lines.append(f"  {etype}: {count} 次")
        lines.append("")

        # 科室分布
        lines.append("【科室分布】")
        for dept, dept_evts in sorted(dept_events.items(), key=lambda x: len(x[1]), reverse=True):
            lines.append(f"  {dept}: {len(dept_evts)} 次")
        lines.append("")

        # 高风险设备
        lines.append("【高风险设备 TOP5】")
        reporter = StructuredReporter()
        ranked = reporter.rank_devices_by_risk(filtered)[:5]
        for item in ranked:
            dev_name = item["device_id"]
            if device_info_map and item["device_id"] in device_info_map:
                dev_name = f"{device_info_map[item['device_id']].device_name} ({item['device_id']})"
            lines.append(f"  {item['rank']}. {dev_name}: 风险评分 {item['risk_score']:.1f}")
        lines.append("")

        # 趋势分析
        lines.append("【趋势分析】")
        if stats["severity_distribution"]["CRITICAL"] > 0:
            lines.append("  ⚠️ 检测到 CRITICAL 级别事件，请优先处理！")
        elif stats["severity_distribution"]["WARNING"] > stats["total_events"] * 0.5:
            lines.append("  ⚠️ WARNING 级别事件较多，建议加强监控。")
        else:
            lines.append("  ✓ 事件总体平稳，无明显异常趋势。")

        return "\n".join(lines)

    def generate_weekly_summary(self, events: List[NearMissEvent], device_info_map: Optional[dict] = None) -> str:
        """生成过去7天摘要报告

        Args:
            events: 所有 NearMissEvent 列表
            device_info_map: 设备台账映射

        Returns:
            格式化的摘要文本
        """
        filtered = self._filter_events_by_hours(events, 24 * 7)

        lines = [
            "=" * 60,
            "设备 Near-Miss 周摘要（过去7天）",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"统计周期: 最近 7 天（168 小时）",
            "=" * 60,
            "",
        ]

        if not filtered:
            lines.append("在过去7天内，未检测到Near-Miss事件，设备运行正常。")
            return "\n".join(lines)

        stats = self._calculate_stats(filtered)
        dept_events = self._group_by_department(filtered, device_info_map)
        device_events = self._group_by_device(filtered)

        # 总体统计
        lines.append("【总体统计】")
        lines.append(f"  Near-Miss 事件总数: {stats['total_events']} 次")
        lines.append(f"  日均事件数: {stats['total_events'] / 7:.1f} 次/天")
        lines.append(f"  涉及设备数量: {stats['device_count']} 台")
        lines.append("")

        # 严重程度分布
        lines.append("【严重程度分布】")
        for sev, count in stats["severity_distribution"].items():
            if count > 0:
                pct = count / stats['total_events'] * 100
                lines.append(f"  {sev}: {count} 次 ({pct:.1f}%)")
        lines.append("")

        # 事件类型分布
        lines.append("【事件类型分布】")
        for etype, count in stats["type_distribution"].items():
            if count > 0:
                lines.append(f"  {etype}: {count} 次")
        lines.append("")

        # 科室排名
        lines.append("【科室风险排名】")
        ranked_depts = sorted(dept_events.items(), key=lambda x: len(x[1]), reverse=True)
        for i, (dept, dept_evts) in enumerate(ranked_depts[:5], 1):
            lines.append(f"  {i}. {dept}: {len(dept_evts)} 次")
        lines.append("")

        # 每日趋势（按天统计）
        lines.append("【每日事件趋势】")
        daily_counts = {}
        for event in filtered:
            day_key = event.timestamp.strftime('%Y-%m-%d')
            daily_counts[day_key] = daily_counts.get(day_key, 0) + 1
        for day, count in sorted(daily_counts.items()):
            bar = "█" * min(count, 20)
            lines.append(f"  {day}: {count:3d} {bar}")
        lines.append("")

        # 高风险设备
        lines.append("【高风险设备 TOP10】")
        reporter = StructuredReporter()
        ranked = reporter.rank_devices_by_risk(filtered)[:10]
        for item in ranked:
            dev_name = item["device_id"]
            if device_info_map and item["device_id"] in device_info_map:
                dev_name = f"{device_info_map[item['device_id']].device_name} ({item['device_id']})"
            lines.append(f"  {item['rank']}. {dev_name}: 风险评分 {item['risk_score']:.1f}")

        return "\n".join(lines)

    def generate_periodic_summary(self, events: List[NearMissEvent], period: str, device_info_map: Optional[dict] = None) -> str:
        """生成指定周期的摘要报告

        Args:
            events: 所有 NearMissEvent 列表
            period: 周期类型 ('daily', 'weekly')
            device_info_map: 设备台账映射

        Returns:
            格式化的摘要文本
        """
        if period == "daily":
            return self.generate_daily_summary(events, device_info_map)
        elif period == "weekly":
            return self.generate_weekly_summary(events, device_info_map)
        else:
            return f"不支持的周期类型: {period}"