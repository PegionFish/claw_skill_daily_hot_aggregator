#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可信信源搜索脚本
对过滤版热榜中的每条科技内容进行网页搜索，
尝试匹配新华网/人民日报/Reuters/BBC 等可信信源，
输出带原始信源和追溯信源的完整报告。
"""

import sys
import os
import json
import re
from datetime import datetime, timedelta
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

# ─── 可信信源关键词映射 ────────────────────────────────
CREDIBLE_SOURCES = {
    'xinhuanet.com':       ('✅ 新华网', 'org'),
    'news.cn':             ('✅ 新华社', 'org'),
    'people.com.cn':        ('✅ 人民日报', 'org'),
    'gov.cn':              ('✅ 政府官网', 'org'),
    'cma.gov.cn':          ('✅ 中国气象局', 'org'),
    'most.gov.cn':          ('✅ 科技部', 'org'),
    'miit.gov.cn':          ('✅ 工信部', 'org'),
    'thepaper.cn':          ('✅ 澎湃新闻', 'news'),
    'guancha.cn':           ('✅ 观察者网', 'news'),
    'guancha.':             ('✅ 观察者网', 'news'),
    'jiemian.com':          ('✅ 界面新闻', 'news'),
    'caixin.com':           ('✅ 财新', 'news'),
    'cnstock.cn':           ('✅ 中国证券报', 'news'),
    'eeo.cn':               ('✅ 经济观察报', 'news'),
    'reuters.com':          ('✅ Reuters', 'intl'),
    'bbc.':                 ('✅ BBC', 'intl'),
    'ap.org':               ('✅ AP News', 'intl'),
    'nytimes.com':          ('✅ NYT', 'intl'),
    'wsj.com':              ('✅ WSJ', 'intl'),
    'bloomberg.com':        ('✅ Bloomberg', 'intl'),
    'techcrunch.com':       ('⚠️ TechCrunch', 'tech'),
    'theverge.com':         ('⚠️ The Verge', 'tech'),
    'arstechnica.com':      ('⚠️ Ars Technica', 'tech'),
    '36kr.com':             ('⚠️ 36Kr', 'tech'),
    'huxiu.com':            ('⚠️ 虎嗅', 'tech'),
    'leiphone.com':         ('⚠️ 雷锋网', 'tech'),
    'jiqirexue.com':        ('⚠️ 机器之心', 'tech'),
    'aljazeera.com':        ('✅ Al Jazeera', 'intl'),
}

# 降级信源（中等可信，用于无高可信源时补充）
MEDIA_SOURCES = {
    'sina.com.cn':          ('⚠️ 新浪科技', 'media'),
    'tech.sina.com.cn':     ('⚠️ 新浪科技', 'media'),
    'sohu.com':             ('⚠️ 搜狐科技', 'media'),
    'ifeng.com':            ('⚠️ 凤凰科技', 'media'),
    'donews.com':           ('⚠️ DoNews', 'media'),
    'tmtpost.com':          ('⚠️ 钛媒体', 'media'),
    'qbitai.com':           ('⚠️ 量子位', 'tech'),
    'mit.edu':              ('⚠️ MIT News', 'tech'),
}


def get_source_rating(url: str):
    """对 URL 进行信源评级，返回 (等级文字, 类型)"""
    if not url:
        return ('⚠️ 信源未知', 'unknown')
    url_lower = url.lower()
    for keyword, (name, stype) in CREDIBLE_SOURCES.items():
        if keyword.lower() in url_lower:
            return (name, stype)
    for keyword, (name, stype) in MEDIA_SOURCES.items():
        if keyword.lower() in url_lower:
            return (name, stype)
    return ('⚠️ 信源未知', 'unknown')


def is_high_credible(url: str) -> bool:
    """是否为可信机构/官方媒体"""
    _, stype = get_source_rating(url)
    return stype in ('org', 'news', 'intl')


def is_tech_credible(url: str) -> bool:
    """是否为可信科技媒体"""
    _, stype = get_source_rating(url)
    return stype in ('org', 'news', 'intl', 'tech')


# ─── 过滤逻辑（复用） ──────────────────────────────────
EXCLUDE_KEYWORDS = [
    '尹锡悦', '弹劾', '韩国总统', '朴槿惠', '文在寅',
    '敏昂莱', '果敢', '缅甸内战',
    '特朗普', '拜登', '美国大选',
    '俄乌', '俄罗斯', '乌克兰', '普京', '泽连斯基',
    '丹麦', '格陵兰',
    '清明', '祭祀', '扫墓', '清明节',
    '娱乐', '明星', '塌房', '八卦',
    '落马', '被查', '双开', '开除党籍',
    '航天少帅', '马兴瑞',
    '年报', '季报', '财报', '营收', '利润',
    '房产', '房价', '楼市',
    '进球', '足球', '篮球', '欧冠', '世界杯',
]

INCLUDE_TAGS = [
    'AI', '人工智能', '大模型', 'LLM', 'ChatGPT', 'GPT',
    'Claude', 'Gemini', 'Copilot', 'DeepSeek', '通义', '文心', 'Kimi', '豆包',
    '芯片', '半导体', '光刻', '晶圆', '代工', '处理器',
    'GPU', 'CPU', 'H100', '英伟达', 'AMD', 'Intel', '高通',
    '台积电', 'ASML', '三星半导体',
    '机器人', '自动驾驶', '无人驾驶', '智能驾驶', '新能源',
    '新能源汽车', '电动车', '特斯拉', '比亚迪', '蔚来', '理想',
    '太空算力', '卫星', '火箭', '航天', '星舰', 'SpaceX',
    'iPhone', 'iOS', 'Android', '小米', '华为', '苹果', '三星', 'OPPO', 'vivo', '荣耀',
    '腾讯', '阿里', '字节', '百度', '美团', '拼多多', '京东', '网易', '滴滴',
    '互联网', '平台', '电商', '直播', '短视频',
    '游戏', '手游', '端游', 'Steam', '原神', '黑神话', 'Switch', 'PlayStation', 'Xbox',
    'B站', '抖音', '快手', 'UP主',
    '二次元', '动漫', '动画', '番剧', '漫画',
    '开源', 'Linux', 'Python', '程序员', '开发者', 'GitHub',
    '关税', '贸易战', '芯片禁令', '出口管制', '制裁',
    'AI监管', 'AI政策', '数字税', '反垄断', 'DeepSeek',
]

CREDIBLE_ONLY_INCLUDE_TAGS = [
    # 只在这些领域才要求可信信源
    'AI', '人工智能', '大模型', 'LLM', 'ChatGPT', 'GPT',
    'Claude', 'Gemini', 'DeepSeek', '通义', '文心', 'Kimi', '豆包',
    '芯片', '半导体', '光刻', '台积电', '英伟达', 'AMD', 'Intel',
    '太空算力', '卫星', '火箭', '航天', 'SpaceX',
    'Robot', 'AI', '大模型',
]


def is_excluded(title: str) -> bool:
    title_lower = title.lower()
    for kw in EXCLUDE_KEYWORDS:
        if kw.lower() in title_lower:
            return True
    return False


def is_tech_related(title: str) -> bool:
    if is_excluded(title):
        return False
    title_lower = title.lower()
    for tag in INCLUDE_TAGS:
        if tag.lower() in title_lower:
            return True
    return False


def needs_credible_source(title: str) -> bool:
    """判断该标题是否需要可信信源追溯（先排除，再匹配）"""
    if is_excluded(title):
        return False
    title_lower = title.lower()
    for tag in CREDIBLE_ONLY_INCLUDE_TAGS:
        if tag.lower() in title_lower:
            return True
    return False


def get_hit_reason(title: str) -> str:
    title_lower = title.lower()
    for tag in INCLUDE_TAGS:
        if tag.lower() in title_lower:
            return tag
    return ''


def get_latest_report():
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
    reports_dir = os.path.join(SCRIPT_DIR, 'hot_reports')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    fpath = os.path.join(reports_dir, f'daily_report_{yesterday}.json')
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def extract_tech_keywords(data, top_n=8):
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


# ─── 主报告生成 ────────────────────────────────────────
# 注意：本脚本不执行网络搜索，搜索由调用方（AI）完成
# 本脚本输出需要搜索的条目列表 + 最终报告模板


def generate_credible_source_manifest():
    """
    生成需要搜索的条目清单（供 AI 搜索用）
    返回格式：[(平台, 排名, 标题, 原始URL, 搜索关键词), ...]
    """
    result = get_latest_report()
    if not result:
        return []

    data, filename = result
    manifest = []
    platform_names = {
        'bilibili': 'B站',
        'douyin': '抖音',
        'weibo': '微博',
        'toutiao': '头条',
    }

    for pid, items in data.get('data', {}).items():
        pname = platform_names.get(pid, pid)
        for item in items:
            title = item.get('title', '')
            if is_tech_related(title) and needs_credible_source(title):
                url = item.get('url', '')
                # 提取搜索关键词
                reason = get_hit_reason(title)
                search_kw = f"{title} {reason} site:xinhuanet.com OR site:people.com.cn OR site:thepaper.cn OR site:reuters.com"
                manifest.append({
                    'platform': pname,
                    'rank': item.get('rank', '?'),
                    'title': title,
                    'original_url': url,
                    'reason': reason,
                    'search_kw': search_kw,
                })

    return manifest


def generate_pending_report():
    """生成待补充信源的报告（展示哪些条目需要搜索）"""
    result = get_latest_report()
    if not result:
        return "⚠️ 暂无数据"

    data, filename = result
    date_str = data.get('date', '')
    manifest = generate_credible_source_manifest()

    lines = [
        f"📅 **{date_str} — 科技热榜可信信源追溯**",
        f"📁 `{filename}`",
        "",
        f"共 {len(manifest)} 条需要追溯信源：",
        ""
    ]

    for i, item in enumerate(manifest, 1):
        lines.append(f"{i}. 【{item['platform']} #{item['rank']}】{item['title']}")
        lines.append(f"   🔍 搜索关键词：{item['search_kw']}")
        lines.append(f"   📎 原始来源：{item['original_url']}")
        lines.append("")

    lines.append("─" * 40)
    lines.append("⚠️ 以上条目需要 AI 执行网页搜索以确认可信信源")

    return '\n'.join(lines)


if __name__ == '__main__':
    # 不带参数：输出待搜索清单
    print(generate_pending_report())
