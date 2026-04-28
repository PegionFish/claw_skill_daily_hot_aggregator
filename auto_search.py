#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可信信源自动搜索脚本
用 DuckDuckGo HTML 搜索每个需要追溯的条目，
匹配新华网/人民日报/Reutes 等可信信源，
结果存入 JSON 供后续报告生成使用。
"""

import sys
import os
import json
import urllib.request
import urllib.parse
import re
import time
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

CREDIBLE_PATTERNS = [
    # (domain regex, source name)
    (r'xinhuanet\.com', '✅ 新华网'),
    (r'news\.cn[/|?]', '✅ 新华社'),
    (r'people\.com\.cn', '✅ 人民日报'),
    (r'gov\.cn', '✅ 政府官网'),
    (r'thepaper\.cn', '✅ 澎湃新闻'),
    (r'guancha\.cn', '✅ 观察者网'),
    (r'jiemian\.com', '✅ 界面新闻'),
    (r'caixin\.com', '✅ 财新'),
    (r'eeo\.cn', '✅ 经济观察报'),
    (r'reuters\.com', '✅ Reuters'),
    (r'bbc\.(co\.uk|com)', '✅ BBC'),
    (r'ap\.org', '✅ AP News'),
    (r'nytimes\.com', '✅ NYT'),
    (r'wsj\.com', '✅ WSJ'),
    (r'bloomberg\.com', '✅ Bloomberg'),
    (r'aljazeera\.com', '✅ Al Jazeera'),
    (r'techcrunch\.com', '⚠️ TechCrunch'),
    (r'theverge\.com', '⚠️ The Verge'),
    (r'arstechnica\.com', '⚠️ Ars Technica'),
    (r'36kr\.com', '⚠️ 36Kr'),
    (r'huxiu\.com', '⚠️ 虎嗅'),
]


def search_credible_sources(keyword: str, min_results=3) -> list:
    """
    对一个关键词搜索，提取可信信源链接。
    使用 DuckDuckGo HTML（POST 方式）。
    """
    results = []
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Referer': 'https://html.duckduckgo.com/',
    }

    # DuckDuckGo HTML 使用 POST
    try:
        post_data = urllib.parse.urlencode({'q': keyword}).encode('utf-8')
        req = urllib.request.Request(
            'https://html.duckduckgo.com/html/',
            data=post_data,
            headers=headers
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode('utf-8', errors='ignore')

        # DuckDuckGo HTML 结果结构
        link_pattern = re.compile(
            r'<a[^>]+class="result__a"[^>]+href="(https?://[^"]+)"',
            re.IGNORECASE
        )

        found = set()
        for match in re.finditer(link_pattern, html):
            url = match.group(1).strip()

            if not url or url in found:
                continue
            if any(bad in url.lower() for bad in ['google.com', 'bing.com', 'duckduckgo', 'facebook.com', 'twitter.com', 'youtube.com']):
                continue

            # 提取标题
            title_match = re.search(
                r'<a[^>]+class="result__a"[^>]*>(.*?)</a>',
                match.group(0),
                re.DOTALL
            )
            title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip() if title_match else ''

            # 检查是否命中可信信源
            for pattern, source_name in CREDIBLE_PATTERNS:
                if re.search(pattern, url, re.IGNORECASE):
                    results.append({
                        'source': source_name,
                        'url': url,
                        'title': title[:200] if title else '',
                        'engine': 'DuckDuckGo',
                    })
                    found.add(url)
                    break

    except Exception as e:
        pass  # 静默失败，尝试备用引擎

    # 按可信度排序
    order = {'org': 0, 'news': 1, 'intl': 2, 'tech': 3, 'media': 4}
    def sort_key(r):
        for pattern, name in CREDIBLE_PATTERNS:
            if re.search(pattern, r['url'], re.IGNORECASE):
                for k, v in order.items():
                    if k in name:
                        return v
        return 5

    results.sort(key=sort_key)
    return results[:min_results]


def load_latest_report():
    reports_dir = os.path.join(SCRIPT_DIR, 'hot_reports')
    if not os.path.exists(reports_dir):
        return None, None
    files = [f for f in os.listdir(reports_dir)
             if f.startswith('daily_report_') and f.endswith('.json')]
    if not files:
        return None, None
    files.sort(reverse=True)
    with open(os.path.join(reports_dir, files[0]), 'r', encoding='utf-8') as f:
        return json.load(f), files[0]


def get_items_needing_search():
    """获取需要追溯信源的条目"""
    # 内联排除规则
    EXCLUDE_KEYWORDS = [
        '尹锡悦', '弹劾', '韩国总统', '朴槿惠',
        '敏昂莱', '果敢', '缅甸内战',
        '特朗普', '拜登', '美国大选',
        '俄乌', '俄罗斯', '乌克兰', '普京',
        '清明', '祭祀', '扫墓', '清明节',
        '娱乐', '明星', '塌房', '八卦',
        '落马', '被查', '双开', '开除党籍',
        '航天少帅', '马兴瑞',
        '年报', '季报', '财报', '营收',
        '房产', '房价', '楼市',
        '足球', '篮球', '欧冠', '世界杯',
    ]

    INCLUDE_TAGS = [
        'AI', '人工智能', '大模型', 'LLM', 'ChatGPT', 'GPT',
        'Claude', 'Gemini', 'DeepSeek', '通义', '文心', 'Kimi', '豆包',
        '芯片', '半导体', '光刻', '晶圆', '代工', '处理器',
        'GPU', 'CPU', 'H100', '英伟达', 'AMD', 'Intel', '高通',
        '台积电', 'ASML', '三星半导体',
        '机器人', '自动驾驶', '无人驾驶', '智能驾驶',
        '新能源汽车', '电动车', '特斯拉', '比亚迪', '蔚来', '理想',
        '太空算力', '卫星', '火箭', '航天', '星舰', 'SpaceX',
        'iPhone', 'iOS', 'Android', '小米', '华为', '苹果', '三星',
        '腾讯', '阿里', '字节', '百度', '美团', '拼多多', '京东',
        '互联网', '平台', '电商', '直播', '短视频',
        '游戏', '手游', '端游', 'Steam', '原神', '黑神话',
        'B站', '抖音', '快手', 'UP主',
        '二次元', '动漫', '动画', '番剧', '漫画',
        '开源', 'Linux', 'Python', '程序员', '开发者', 'GitHub',
        '关税', '贸易战', '芯片禁令', '出口管制', '制裁',
        'AI监管', 'AI政策', '数字税', '反垄断',
    ]

    CREDIBLE_NEED_TAGS = [
        'AI', '人工智能', '大模型', 'LLM', 'ChatGPT', 'GPT',
        'Claude', 'Gemini', 'DeepSeek', '通义', '文心', 'Kimi', '豆包',
        '芯片', '半导体', '光刻', '台积电', '英伟达', 'AMD', 'Intel',
        '太空算力', '卫星', '火箭', '航天', 'SpaceX',
    ]

    data, filename = load_latest_report()
    if not data:
        return []

    platform_names = {
        'bilibili': 'B站', 'douyin': '抖音',
        'weibo': '微博', 'toutiao': '头条',
    }

    items = []
    for pid, items_raw in data.get('data', {}).items():
        pname = platform_names.get(pid, pid)
        for item in items_raw:
            title = item.get('title', '')
            title_lower = title.lower()

            # 排除
            if any(kw.lower() in title_lower for kw in EXCLUDE_KEYWORDS):
                continue
            # 科技相关
            if not any(tag.lower() in title_lower for tag in INCLUDE_TAGS):
                continue
            # 需要可信信源
            if not any(tag.lower() in title_lower for tag in CREDIBLE_NEED_TAGS):
                continue

            items.append({
                'platform': pname,
                'rank': item.get('rank', '?'),
                'title': title,
                'value': item.get('value_text', ''),
                'original_url': item.get('url', ''),
            })

    return items


def main():
    output_file = os.path.join(SCRIPT_DIR, 'hot_reports', 'credible_sources.json')

    items = get_items_needing_search()
    print(f"📋 共 {len(items)} 条需要追溯可信信源")

    all_sources = {}
    for i, item in enumerate(items, 1):
        print(f"\n[{i}/{len(items)}] 搜索：{item['title'][:40]}...")
        sources = search_credible_sources(item['title'])
        all_sources[item['title']] = sources

        if sources:
            for s in sources:
                print(f"  → {s['source']}: {s['title'][:50]}")
        else:
            print(f"  ⚠️ 未找到可信信源")
        time.sleep(1)

    # 保存结果
    result = {
        'date': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'items': items,
        'sources': all_sources,
    }

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 信源追溯完成，已保存: {output_file}")
    print(f"   共追溯 {sum(len(v) for v in all_sources.values())} 个可信信源")

    return result


if __name__ == '__main__':
    main()
