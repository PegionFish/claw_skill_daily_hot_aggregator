#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
科技向热榜分析 v2 - 基于过滤规则 + 信源质量标注
排除：人事调动、年报点评、纯政治、纯娱乐
"""

import sys
import os
import json
from datetime import datetime, timedelta
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

# ─── 排除规则 ───────────────────────────────────────────────
# EXCLUDE_KEYWORDS：命中即排除（政治/社会/娱乐/一般人事）
EXCLUDE_KEYWORDS = [
    # 纯政治
    '尹锡悦', '弹劾', '韩国总统', '朴槿惠', '文在寅',
    '敏昂莱', '果敢', '缅甸内战',
    '特朗普', '拜登', '美国大选',
    '俄乌', '俄罗斯', '乌克兰', '普京', '泽连斯基',
    '丹麦', '格陵兰',
    # 社会/生活
    '清明', '祭祀', '扫墓', '清明节', '清明祭',
    '扫墓', '祭祀', '英烈', '烈士',
    # 一般娱乐
    '娱乐', '明星', '塌房', '八卦', '绯闻',
    '综艺', '电影', '电视剧',
    '演唱会', '歌手', '选秀',
    # 人事调动/落马（科技背景官员的人事不归科技类）
    '落马', '被查', '双开', '开除党籍',
    '航天少帅', '马兴瑞',  # 科技背景官员人事，非科技行业新闻
    # 年报/一般财经（非科技相关）
    '年报', '季报', '财报', '营收', '利润',
    '房产', '房价', '楼市', '买房', '烂尾',
    '进球', '足球', '篮球', '欧冠', '世界杯',
]

# ─── 科技保留标签 ───────────────────────────────────────────
INCLUDE_TAGS = [
    # 核心科技行业
    'AI', '人工智能', '大模型', 'LLM', 'ChatGPT', 'GPT',
    'Claude', 'Gemini', 'Copilot', 'DeepSeek', '通义', '文心', 'Kimi', '豆包',
    '芯片', '半导体', '光刻', '晶圆', '代工', '处理器',
    'GPU', 'CPU', 'H100', '英伟达', 'AMD', 'Intel', '高通', '联发科',
    '台积电', 'ASML', '三星半导体',
    '机器人', '自动驾驶', '无人驾驶', '智能驾驶', '新能源',
    '新能源汽车', '电动车', '特斯拉', '比亚迪', '蔚来', '理想',
    '太空算力', '卫星', '火箭', '航天', '星舰', 'SpaceX',
    'iPhone', 'iOS', 'Android', '小米', '华为', '苹果', '三星', 'OPPO', 'vivo', '荣耀',
    '腾讯', '阿里', '字节', '百度', '美团', '拼多多', '京东', '网易', '滴滴',
    '互联网', '平台', '电商', '直播', '短视频',
    '游戏', '手游', '端游', 'Steam', '原神', '黑神话', 'Switch', 'PlayStation', 'Xbox',
    'B站', '抖音', '快手', 'UP主', '弹幕',
    '二次元', '动漫', '动画', '番剧', '漫画', '轻小说',
    '开源', 'Linux', 'Python', '程序员', '开发者', 'GitHub',
    # 科技相关国际/政策
    '关税', '贸易战', '芯片禁令', '出口管制', '制裁',
    'AI监管', 'AI政策', '数字税', '反垄断',
    'DeepSeek', '美国商务部', '实体清单',
]

# ─── 信源质量评级 ───────────────────────────────────────────
# 基于 Wikipedia RS 定义 + 热榜平台特性
SOURCE_RATINGS = {
    # 高可信：专业新闻机构
    'reuters.com':        '✅ 高可信：Reuters',
    'bbc.':              '✅ 高可信：BBC',
    'npr.org':           '✅ 高可信：NPR',
    'aljazeera.':        '✅ 高可信：Al Jazeera',
    'ap.org':            '✅ 高可信：AP News',
    'reuters.com':        '✅ 高可信：Reuters',
    'bloomberg.':        '✅ 高可信：Bloomberg',
    'ft.com':            '✅ 高可信：FT',
    'wsj.':              '✅ 高可信：WSJ',
    'nytimes.':          '✅ 高可信：NYT',
    'theguardian.':      '✅ 高可信：The Guardian',
    '人民日报':           '✅ 高可信：人民日报',
    '新华社':             '✅ 高可信：新华社',
    '央视':              '✅ 高可信：央视',
    '澎湃新闻':           '✅ 高可信：澎湃新闻',
    '财新':              '✅ 高可信：财新',
    '经济观察报':          '✅ 高可信：经济观察报',
    # 中等可信：行业/专业媒体
    '36kr.':             '⚠️ 中可信：36Kr',
    '虎嗅':              '⚠️ 中可信：虎嗅',
    '钛媒体':            '⚠️ 中可信：钛媒体',
    '品玩':              '⚠️ 中可信：品玩',
    'PingWest':          '⚠️ 中可信：PingWest',
    'TechCrunch':        '⚠️ 中可信：TechCrunch',
    'The Verge':         '⚠️ 中可信：The Verge',
    'Ars Technica':      '⚠️ 中可信：Ars Technica',
    'Solidot':           '⚠️ 中可信：Solidot',
    '少数派':            '⚠️ 中可信：少数派',
    '量子位':            '⚠️ 中可信：量子位',
    '机器之心':           '⚠️ 中可信：机器之心',
    'AI科技媒体':         '⚠️ 中可信：AI科技媒体',
    # 平台内容（低可信，仅供参考）
    'b23.tv':            '📺 B站视频（内容发布者文责自负）',
    'bili':              '📺 B站视频（内容发布者文责自负）',
    'douyin.com':        '🎵 抖音话题（搜索聚合，非原始报道）',
    'weibo.com':         '🔍 微博热搜（话题聚合，真实性需核实）',
    'toutiao.com':       '📰 今日头条（平台推荐，真实性需核实）',
    # 未知
    's.weibo.com':       '🔍 微博话题（搜索聚合，真实性需核实）',
    'search':            '🔍 搜索结果页（非原始报道）',
}


def rate_source(url: str) -> str:
    """对 URL 进行信源评级"""
    if not url:
        return '⚠️ 信源未知'
    url_lower = url.lower()
    for keyword, rating in SOURCE_RATINGS.items():
        if keyword.lower() in url_lower:
            return rating
    return '⚠️ 信源未知'


def is_excluded(title: str) -> bool:
    """是否命中排除关键词"""
    title_lower = title.lower()
    for kw in EXCLUDE_KEYWORDS:
        if kw.lower() in title_lower:
            return True
    return False


def is_tech_related(title: str) -> bool:
    """是否科技相关"""
    if is_excluded(title):
        return False
    title_lower = title.lower()
    for tag in INCLUDE_TAGS:
        if tag.lower() in title_lower:
            return True
    return False


def get_hit_reason(title: str) -> str:
    """返回命中的保留标签"""
    title_lower = title.lower()
    for tag in INCLUDE_TAGS:
        if tag.lower() in title_lower:
            return tag
    return ''


def get_latest_report():
    """获取最新一期报告"""
    reports_dir = os.path.join(SCRIPT_DIR, 'hot_reports')
    if not os.path.exists(reports_dir):
        return None
    files = [f for f in os.listdir(reports_dir)
             if f.startswith('daily_report_') and f.endswith('.json')]
    if not files:
        return None
    files.sort(reverse=True)
    latest = files[0]
    with open(os.path.join(reports_dir, latest), 'r', encoding='utf-8') as f:
        return json.load(f), latest


def get_previous_report():
    """获取前一天报告"""
    reports_dir = os.path.join(SCRIPT_DIR, 'hot_reports')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    fpath = os.path.join(reports_dir, f'daily_report_{yesterday}.json')
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def extract_tech_keywords(data, top_n=8):
    """提取热词（基于过滤后的标题）"""
    all_titles = []
    for platform, items in data.get('data', {}).items():
        for item in items:
            title = item.get('title', '')
            if title and is_tech_related(title):
                all_titles.append(title)

    keywords = Counter()
    for title in all_titles:
        for i in range(len(title) - 1):
            for length in [2, 3, 4]:
                if i + length <= len(title):
                    word = title[i:i+length]
                    if any('\u4e00' <= c <= '\u9fff' for c in word):
                        keywords[word] += 1

    stop_words = {
        '的是', '什么', '这个', '那个', '怎么', '如何', '可以', '没有', '一个',
        '就是', '不是', '大家', '应该', '已经', '为什么', '我们', '你们',
        '他们', '自己', '一个', '这种', '那种', '有的', '没有',
    }
    filtered = [(k, v) for k, v in keywords.most_common(top_n * 2) if k not in stop_words]
    return filtered[:top_n]


def generate_full_report():
    """生成完整版（非过滤，科技全量）"""
    result = get_latest_report()
    if not result:
        return "⚠️ 暂无数据，请先等待定时抓取完成。", None

    data, filename = result
    date_str = data.get('date', '')

    platform_names = {
        'bilibili': ('📺 B站热门', '播放量'),
        'douyin': ('🎵 抖音热搜', '热度'),
        'weibo': ('🔍 微博热搜', '热度'),
        'toutiao': ('📰 今日头条', '热度'),
    }

    lines = [f"📅 **{date_str} — 全量热榜（含科技/非科技）**"]
    lines.append(f"📁 `{filename}`\n")

    for pid, (pname, unit) in platform_names.items():
        items = data.get('data', {}).get(pid, [])
        if not items:
            continue
        lines.append(f"{'='*45}")
        lines.append(f"{pname}（共 {len(items)} 条）")
        lines.append(f"{'='*45}")
        for item in items:
            rank = item.get('rank', '?')
            title = item.get('title', '')
            value = item.get('value_text', '')
            label = f" [{item.get('label', '')}]" if item.get('label') else ""
            url = item.get('url', '')
            source = rate_source(url)
            # 标记科技相关
            tag = f" [🤖{get_hit_reason(title)}]" if is_tech_related(title) else ""
            lines.append(f"  #{rank} {title}{label}{tag}")
            lines.append(f"     📊 {value} | {source}")
            lines.append(f"     🔗 {url}")
            lines.append("")

    return '\n'.join(lines), filename


def generate_filtered_report():
    """生成过滤版（仅科技相关）"""
    result = get_latest_report()
    if not result:
        return "⚠️ 暂无数据，请先等待定时抓取完成。", None

    data, filename = result
    prev_data = get_previous_report()
    date_str = data.get('date', '')
    platforms_data = data.get('data', {})

    platform_names = {
        'bilibili': ('📺 B站热门', '播放量'),
        'douyin': ('🎵 抖音热搜', '热度'),
        'weibo': ('🔍 微博热搜', '热度'),
        'toutiao': ('📰 今日头条', '热度'),
    }

    lines = [
        f"📅 **{date_str} — 科技向过滤热榜**",
        f"（仅展示科技/互联网/科技财经/科技政策相关，#标签=命中原因）",
        f"📁 `{filename}`",
        "",
    ]

    total_tech = 0
    total_all = 0
    tech_items_by_platform = {}

    for pid, (pname, unit) in platform_names.items():
        items = platforms_data.get(pid, [])
        tech_items = [item for item in items if is_tech_related(item.get('title', ''))]
        tech_items_by_platform[pid] = tech_items
        total_all += len(items)
        total_tech += len(tech_items)

        if not items:
            continue

        lines.append(f"{'='*45}")
        lines.append(f"{pname}（科技向 {len(tech_items)}/{len(items)} 条）")
        lines.append(f"{'='*45}")

        if not tech_items:
            lines.append("  （无科技相关内容）")
        else:
            for item in tech_items:
                rank = item.get('rank', '?')
                title = item.get('title', '')
                value = item.get('value_text', '')
                label = f" [{item.get('label', '')}]" if item.get('label') else ""
                url = item.get('url', '')
                reason = get_hit_reason(title)
                source = rate_source(url)

                lines.append(f"  #{rank} {title}{label}")
                lines.append(f"     📊 {value} | 🔗 {url}")
                lines.append(f"     {source} | 🤖命中标签: {reason}")
                lines.append("")

    # 热词（基于科技标题）
    tech_titles_data = {'data': {pid: tech_items_by_platform.get(pid, []) for pid in platforms_data}}
    keywords = extract_tech_keywords(tech_titles_data, 10)
    lines.append(f"{'='*45}")
    lines.append("🔥 科技热词 TOP10：")
    if keywords:
        lines.append("  " + "  ".join([f"{k}({v})" for k, v in keywords]))
    else:
        lines.append("  （今日科技内容偏少，无统计意义）")
    lines.append("")

    # 环比变化（仅科技向）
    if prev_data:
        prev_tech = {}
        for pid, items in prev_data.get('data', {}).items():
            prev_tech[pid] = {item.get('title', '') for item in items if is_tech_related(item.get('title', ''))}

        new_items = []
        for pid, items in tech_items_by_platform.items():
            for item in items:
                title = item.get('title', '')
                if title and title not in prev_tech.get(pid, set()):
                    new_items.append((platform_names.get(pid, (pid, ''))[0], title))

        lines.append(f"{'='*45}")
        lines.append(f"🆕 科技话题新上榜（相比昨日）：")
        if new_items:
            for ch, t in new_items[:8]:
                lines.append(f"  [新 {ch}] {t}")
        else:
            lines.append("  （今日科技热榜话题与昨日基本一致）")
        lines.append("")

    # 摘要
    lines.append(f"{'='*45}")
    lines.append(f"📊 覆盖率：今日科技内容 {total_tech}/{total_all} 条（{total_all and f'{total_tech*100//total_all}%' or '0%'}）")

    return '\n'.join(lines), filename


if __name__ == '__main__':
    report_type = sys.argv[1] if len(sys.argv) > 1 else 'filtered'

    if report_type == 'full':
        output, fn = generate_full_report()
    else:
        output, fn = generate_filtered_report()

    print(output)
    if fn:
        print(f"\n[报告生成完毕: {fn}]")
