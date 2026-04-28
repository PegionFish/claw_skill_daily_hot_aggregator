#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日热榜定时抓取脚本
由 OpenClaw cron 定时调用，保存到 hot_reports/ 目录
"""

import sys
import os

# 确保编码
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

# 将 skill 目录加入路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from fetch_all import HotAggregator, generate_summary
from datetime import datetime
import json

def main():
    report_date = datetime.now().strftime('%Y-%m-%d')
    output_file = os.path.join(SCRIPT_DIR, 'hot_reports', f'daily_report_{report_date}.json')

    aggregator = HotAggregator()
    all_data = aggregator.fetch_all(top=10)

    total = sum(len(v) for v in all_data.values())
    platforms = sum(1 for v in all_data.values() if v)

    result = {
        'date': f"{report_date} {datetime.now().strftime('%H:%M')}",
        'report_date': report_date,
        'platforms': {k: len(v) for k, v in all_data.items()},
        'total_items': total,
        'platforms_with_data': platforms,
        'data': all_data
    }

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"[OK] 热榜已保存: {output_file}")
    print(f"     获取 {total} 条数据，覆盖 {platforms} 个平台")

    return result

if __name__ == '__main__':
    main()
