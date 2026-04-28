#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
最终报告生成器 - 整合国内热榜 + 英文热点
同时输出：国内热榜（完整版）+ 国内科技过滤版 + 英文热点（信源追溯版）
"""

import sys, os, json
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def load_report():
    reports_dir = os.path.join(SCRIPT_DIR, 'hot_reports')
    files = sorted(
        [f for f in os.listdir(reports_dir)
         if f.startswith('daily_report_') and f.endswith('.json')],
        reverse=True
    )
    if files:
        with open(os.path.join(reports_dir, files[0]), 'r', encoding='utf-8') as f:
            return json.load(f), files[0]
    return {}, ''


def load_credible_sources():
    fpath = os.path.join(SCRIPT_DIR, 'hot_reports', 'credible_sources.json')
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'items': [], 'sources': {}}


def load_traced_english():
    """读取已信源追溯的英文热点"""
    fpath = os.path.join(SCRIPT_DIR, 'hot_reports', 'english_news_traced.json')
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'items': []}


def load_filtered_summary():
    fpath = '/tmp/hot_summary_filtered.txt'
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return f.read()
    return None


def generate():
    report_data, report_file = load_report()
    cred_data = load_credible_sources()
    en_data = load_traced_english()
    date_str = report_data.get('date', '')

    sources_map = cred_data.get('sources', {})

    # ── 国内过滤逻辑 ─────────────────────────────────────
    EXCLUDE = ['尹锡悦', '弹劾', '缅甸', '清明', '祭祀', '扫墓',
                '娱乐', '明星', '落马', '马兴瑞', '年报', '财报', '足球']
    INCLUDE_TAGS = [
        'AI', '大模型', 'LLM', 'ChatGPT', 'Claude', 'DeepSeek',
        '芯片', '半导体', '光刻', 'GPU', '英伟达', 'AMD', 'Intel',
        '太空算力', '卫星', '火箭', '航天', 'SpaceX',
        '机器人', '自动驾驶', '新能源', '特斯拉', '比亚迪',
        '华为', '苹果', '小米', '腾讯', '字节', '百度',
        '游戏', '原神', 'Steam', 'B站', '抖音', 'UP主',
        '关税', '贸易战', '芯片禁令', '制裁',
    ]

    def is_tech(title):
        t = title.lower()
        return not any(e.lower() in t for e in EXCLUDE) and any(tag.lower() in t for tag in INCLUDE_TAGS)

    def get_hit_reason(title):
        t = title.lower()
        for tag in INCLUDE_TAGS:
            if tag.lower() in t:
                return tag
        return ''

    platform_names = {
        'bilibili': ('📺 B站', '播放'),
        'douyin': ('🎵 抖音', '热度'),
        'weibo': ('🔍 微博', '热度'),
        'toutiao': ('📰 头条', '热度'),
    }

    all_tech = []
    for pid, items in report_data.get('data', {}).items():
        pname = platform_names.get(pid, (pid, ''))[0]
        for item in items:
            title = item.get('title', '')
            if is_tech(title):
                all_tech.append({
                    'platform': pname,
                    'rank': item.get('rank', '?'),
                    'title': title,
                    'value': item.get('value_text', ''),
                    'url': item.get('url', ''),
                    'reason': get_hit_reason(title),
                    'sources': sources_map.get(title, []),
                })

    # ── 英文热点 ────────────────────────────────────────
    en_items = en_data.get('items', [])

    # 分类：lang=zh → 中文IT热点，lang=en → 英文热点
    en_zh = [e for e in en_items if e.get('lang', 'en') == 'zh']
    en_en = [e for e in en_items if e.get('lang', 'en') == 'en']

    lines = []
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    lines.append(f"📅 **{now} — 热点报告**")
    lines.append("")

    # ═══════════════════════════════════════════════════════
    # 国内热榜
    # ═══════════════════════════════════════════════════════
    lines.append("═" * 56)
    lines.append("🇨🇳 国内热榜（4平台 × Top 10 = 40条）")
    lines.append(f"  完整版 → /tmp/hot_summary_full.txt")
    lines.append("═" * 56)

    if not all_tech:
        lines.append("今日无科技相关条目（节假日效应）")
    else:
        for item in all_tech:
            lines.append(f"\n【{item['platform']} #{item['rank']}】{item['title']}")
            lines.append(f"   📊 {item['value']} | 🤖 {item['reason']}")
            srcs = item['sources']
            if srcs:
                for s in srcs:
                    src_name = s.get('source', '?')
                    src_url = s.get('url', '?')
                    # 选择合适图标
                    if any(k in src_name for k in ['人民', '新华', '澎湃', '观察', '界面', '央视', '经济观察']):
                        icon = '📰'
                    elif 'gov' in src_url or '政府' in src_name:
                        icon = '🏛️'
                    elif any(k in src_name for k in ['Reuters', 'BBC', 'AP', 'NYT', 'NPR']):
                        icon = '🌍'
                    elif any(k in src_name for k in ['36Kr', '虎嗅', '机器之心', '钛媒体']):
                        icon = '💻'
                    else:
                        icon = '📱'
                    lines.append(f"   {icon} {src_name} → {src_url}")
            else:
                lines.append(f"   🔗 {item['url']}")

    lines.append(f"\n覆盖率：{len(all_tech)}/40 条")

    # ── 中文 IT 热点 ───────────────────────────────────
    # 只展示有链接的条目（已追溯到原始页面）
    en_zh_valid = [e for e in en_zh if e.get('url') and e.get('source') != 'Not found']
    if en_zh_valid:
        lines.append("")
        lines.append("═" * 56)
        zh_names = list({e.get('source','') for e in en_zh_valid})
        lines.append(f"🏠 中文IT热点（{'/'.join(sorted(zh_names))} · 信源追溯）")
        lines.append("═" * 56)
        lines.append("")
        for i, item in enumerate(en_zh_valid, 1):
            title = item.get('title', '')
            url = item.get('url', '')
            published = item.get('published', '')
            lines.append(f"{i}. {title}")
            if url:
                lines.append(f"   🔗 {url}")
            if published:
                lines.append(f"   📅 {published}")
            lines.append("")

    # ── 英文媒体热点 ─────────────────────────────────
    # 优先展示已追溯到链接的条目，未追溯到的也直接显示原始标题（英文媒体RSS本身即是原创来源）
    en_en_valid = [e for e in en_en if e.get('url') and e.get('source') != 'Not found']
    en_en_fallback = [e for e in en_en if not e.get('url') or e.get('source') == 'Not found']

    if en_en_valid or en_en_fallback:
        all_en_sources = sorted({e.get('source','') for e in en_en if e.get('title')})
        lines.append("")
        lines.append("═" * 56)
        lines.append("🌍 英文科技热点（" + '/ '.join(all_en_sources) + "）")
        lines.append("═" * 56)
        lines.append("")

        idx = 1
        # 已追溯到链接的
        for item in en_en_valid:
            title = item.get('title', '')
            url = item.get('url', '')
            rating = item.get('rating', '🔍')
            source = item.get('source', 'Unknown')
            published = item.get('published', '')
            lines.append(f"{idx}. {rating} [{source}] {title}")
            if url:
                lines.append(f"   🔗 {url}")
            if published:
                lines.append(f"   📅 {published}")
            lines.append("")
            idx += 1

        # 未追溯到的——RSS原始链接本身即是来源，直接显示
        for item in en_en_fallback:
            title = item.get('title', '')
            link = item.get('link', '') or item.get('original_rss_url', '')
            source = item.get('source', 'Unknown')
            pub_date = item.get('pub_date', '')[:10] if item.get('pub_date') else ''
            if title:
                lines.append(f"{idx}. 🔍 [{source}] {title}")
                if link:
                    lines.append(f"   🔗 {link}")
                if pub_date:
                    lines.append(f"   📅 {pub_date}")
                lines.append("")
                idx += 1

        lines.append(f"信源说明：✅=原创正规/行业媒体  🔍=聚合/未确认")

    lines.append("")
    lines.append("═" * 56)
    lines.append(f"📁 数据文件：daily_report_*.json / english_news_traced.json")
    lines.append(f"🕐 报告生成：{now}")

    return '\n'.join(lines)


if __name__ == '__main__':
    print(generate())
