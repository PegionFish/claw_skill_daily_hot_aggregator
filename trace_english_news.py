#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
英文热点可信信源追溯
用 DuckDuckGo HTML 搜索每个英文条目的原始报道链接和发布时间
"""

import sys, os, json, urllib.request, urllib.parse, re, time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# 原始信源（RSS 聚合了自己的链接，这些是真正的原始发布站点）
ORIGINAL_SOURCE_PATTERNS = [
    # (domain_pattern, source_name, credibility_rating)
    # 最高可信：原创媒体报道
    (r'arstechnica\.com', 'Ars Technica', '✅'),
    (r'techcrunch\.com', 'TechCrunch', '✅'),
    (r'tomshardware\.com', "Tom's Hardware", '✅'),
    (r'wccftech\.com', 'Wccftech', '✅'),
    (r'guru3d\.com', 'Guru3D', '✅'),
    (r'9to5mac\.com', '9to5Mac', '✅'),
    (r'macrumors\.com', 'MacRumors', '✅'),
    (r'ithome\.com', 'IT之家', '✅'),
    (r'36kr\.com', '36Kr', '✅'),
    (r'tmtpost\.com', '钛媒体', '✅'),
    (r'ifanr\.com', '爱范儿', '✅'),
    (r'sspai\.com', '少数派', '✅'),
    (r'solidot\.org', 'Solidot', '✅'),
    (r'bbc\.com', 'BBC News', '✅'),
    (r'bbc\.co\.uk', 'BBC News', '✅'),
    (r'npr\.org', 'NPR', '✅'),
    (r'reuters\.com', 'Reuters', '✅'),
    (r'apnews\.com', 'AP News', '✅'),
    (r'nytimes\.com', 'NYT', '✅'),
    (r'theverge\.com', 'The Verge', '✅'),
    (r'wired\.com', 'Wired', '✅'),
    (r'engadget\.com', 'Engadget', '✅'),
    (r'theguardian\.com', 'The Guardian', '✅'),
    (r'wsj\.com', 'WSJ', '✅'),
    (r'economist\.com', 'The Economist', '✅'),
    (r'space\.com', 'Space.com', '✅'),
    (r'spaceflightnow\.com', 'Spaceflight Now', '✅'),
]

DUCK_SEARCH = 'https://html.duckduckgo.com/html/'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': 'https://html.duckduckgo.com/',
}


def get_credibility(url):
    """返回 (rating_symbol, source_name)"""
    if not url:
        return '🔍', 'Unknown'
    for pat, name, rating in ORIGINAL_SOURCE_PATTERNS:
        if re.search(pat, url, re.IGNORECASE):
            return rating, name
    return '🔍', 'Other'


def search_original_link(keyword, source_hint=''):
    """
    用 DuckDuckGo 搜索原始链接
    返回: (url, published_date_str)
    """
    try:
        # 构造更精确的搜索词（加来源提示）
        query = keyword
        if source_hint:
            query = f"{keyword} {source_hint}"

        post_data = urllib.parse.urlencode({'q': query}).encode('utf-8')
        req = urllib.request.Request(DUCK_SEARCH, data=post_data, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode('utf-8', errors='ignore')

        # 提取链接（优先找原文链接，跳过聚合平台）
        link_pattern = re.compile(
            r'<a[^>]+class="result__a"[^>]+href="(https?://[^"]+)"',
            re.IGNORECASE
        )
        found = set()
        for match in re.finditer(link_pattern, html):
            url = match.group(1).strip()
            if not url or url in found:
                continue
            # 跳过 RSS 聚合站和搜索页本身
            if any(b in url.lower() for b in ['google.com', 'bing.com', 'duckduckgo',
                                                'feeds.feedburner', 'feedproxy.google',
                                                'rss', 'blogspot', 'wordpress']):
                continue
            # 优先返回原始来源（非聚合）
            rating, name = get_credibility(url)
            if rating in ['✅', '⚠️'] or 'com' in url:
                return url, rating, name

        return '', '🔍', 'Not found'

    except Exception as e:
        return '', '🔍', f'Error: {e}'


def process_items(items, batch_limit=10):
    """
    对英文热点条目进行信源追溯
    返回: list of {title, url, rating, source_name, published}
    """
    results = []
    batch_limit = min(batch_limit, len(items))

    for i, item in enumerate(items[:batch_limit], 1):
        title = item.get('title', '')[:80]
        original_url = item.get('link', '')
        source_hint = item.get('source', '')

        print(f"  [{i}/{batch_limit}] 搜索：{title[:50]}...")

        # 如果 RSS 链接已经是原始来源，直接用
        rating, name = get_credibility(original_url)

        if rating == '✅':
            # 已经是可信来源，尝试验证日期
            url = original_url
            pub_date = extract_date_from_url(url) or item.get('pub_date', '')[:10]
            print(f"    → ✅ {name}（RSS 原始链接，直接使用）")
        else:
            # 搜索更原始的信源
            url, rating, name = search_original_link(title, source_hint)
            pub_date = ''
            if url:
                print(f"    → {rating} {name} → {url[:60]}")
            else:
                url = original_url
                print(f"    → ⚠️ 未找到原始源，使用 RSS 链接")

        results.append({
            'title': title,
            'url': url,
            'rating': rating,
            'source': name,
            'published': pub_date,
            'lang': item.get('lang', 'en'),
            'original_rss_url': original_url,
        })

        time.sleep(0.5)

    return results


def extract_date_from_url(url):
    """从 URL 中尝试提取日期（常见于新闻 URL 格式）"""
    # 匹配 /2026/04/03/ 或类似格式
    m = re.search(r'/(\d{4})[/.-](\d{2})[/.-](\d{2})/', url)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return ''


def main():
    # 读取今天的英文热点
    en_file = os.path.join(SCRIPT_DIR, 'hot_reports', 'english_news.json')
    with open(en_file, 'r', encoding='utf-8') as f:
        en_data = json.load(f)

    items = en_data.get('items', [])
    print(f"📋 共 {len(items)} 条英文热点，开始信源追溯（限前10条）...\n")

    traced = process_items(items, batch_limit=40)

    # 保存结果
    output = {
        'date': en_data.get('date', ''),
        'total': len(items),
        'traced': len(traced),
        'items': traced,
    }

    out_file = os.path.join(SCRIPT_DIR, 'hot_reports', 'english_news_traced.json')
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 英文信源追溯完成，已保存: {out_file}")
    print(f"\n📋 追溯结果：")
    for i, item in enumerate(traced, 1):
        print(f"  {i}. {item['rating']} [{item['source']}] {item['title'][:50]}")
        print(f"     🔗 {item['url'][:70]}")
        if item.get('published'):
            print(f"     📅 {item['published']}")

    return output


if __name__ == '__main__':
    main()
