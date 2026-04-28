#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业微信 Webhook 推送脚本
摘要 → Markdown 引导 | 完整报告 → PDF 文件附件（带时间戳，可点击链接）
"""

import urllib.request, json, os, re
from datetime import datetime

try:
    from fpdf import FPDF
    FPDF2_OK = True
except ImportError:
    FPDF2_OK = False

WEBHOOK_KEY = "2d628db5-54f7-42fa-a4c0-c2b204ad0c16"
WEBHOOK_URL  = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={WEBHOOK_KEY}"
UPLOAD_URL    = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/upload_media?key={WEBHOOK_KEY}&type=file"

REPORT_PATH   = "/tmp/hot_final_report.md"
SUMMARY_PATH  = "/tmp/hot_summary_filtered.txt"
MARKDOWN_LIMIT = 1800
SKILL_DIR     = "/Users/pegionfish/.openclaw/workspace/skills/daily-hot-aggregator"


def clean(text):
    """移除 emoji，替换难渲染的 Unicode 字符为 ASCII 等价物"""
    # 移除 emoji（U+1F000 及以上，覆盖所有现代 emoji；
    #     也处理 U+2600–U+2BFF 范围内的 Miscellaneous Symbols 如 ✅ ⚠️）
    text = re.sub(r'[\U0001F000-\U0010FFFF\u2600-\u2BFF]', '', text)
    # bullet
    text = text.replace('\u2022', '-').replace('\u00b7', '-')
    # 引号/破折号
    text = text.replace('\u201c', '"').replace('\u201d', '"')
    text = text.replace('\u2018', "'").replace('\u2019', "'")
    text = text.replace('\u2014', '--').replace('\u2013', '-')
    # 中文括号
    text = text.replace('\uff08', '(').replace('\uff09', ')')
    text = text.replace('\u300c', '"').replace('\u300d', '"')
    text = text.replace('\u300a', '"').replace('\u300b', '"')
    # NBSP
    text = text.replace('\xa0', ' ')
    # markdown 符号
    text = text.replace('**', '').replace('*', '')
    return text.strip()


def send_text(content):
    payload = {"msgtype": "text", "text": {"content": content}}
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8")).get("errcode") == 0


def send_markdown(content):
    payload = {"msgtype": "markdown", "markdown": {"content": content}}
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8")).get("errcode") == 0


def send_file(filepath):
    if not os.path.exists(filepath):
        print(f"WARNING: file not found: {filepath}")
        return False
    boundary = f"----FormBoundary{datetime.now().strftime('%s')}"
    filename = os.path.basename(filepath)
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: text/plain\r\n\r\n"
    ).encode("utf-8")
    with open(filepath, "rb") as f:
        body += f.read() + b"\r\n"
    body += f"--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        UPLOAD_URL, data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"ERROR upload: {e}")
        return False
    if result.get("errcode") != 0:
        print(f"ERROR upload: {result.get('errmsg')}")
        return False
    media_id = result.get("media_id")
    print(f"UPLOADED media_id={media_id}")
    payload2 = {"msgtype": "file", "file": {"media_id": media_id}}
    req2 = urllib.request.Request(
        WEBHOOK_URL,
        data=json.dumps(payload2, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req2, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8")).get("errcode") == 0


def generate_pdf(md_content, output_path, report_date):
    """生成 PDF：Hiragino 字体，中文正常显示，URL 可点击"""
    if not FPDF2_OK:
        print("fpdf2 not installed")
        return False

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)

    # 加载 Hiragino（支持中日韩文字）
    FONT_CJK = 'Hiragino'
    try:
        pdf.add_font(FONT_CJK, '', '/System/Library/Fonts/Hiragino Sans GB.ttc')
    except Exception:
        FONT_CJK = 'Helvetica'

    pdf.add_page()

    def safe_cell(text, size=10, color=(20, 20, 20), h=8):
        """安全写入一行（黑体无效时降级）"""
        t = clean(text)
        if not t:
            return
        try:
            pdf.set_font(FONT_CJK, '', size)
            pdf.set_text_color(*color)
            pdf.cell(0, h, t, new_x='LMARGIN', new_y='NEXT')
        except Exception:
            pass

    def section_bar(text):
        """深色区块标题"""
        pdf.ln(4)
        pdf.set_fill_color(22, 22, 22)
        pdf.set_text_color(255, 255, 255)
        try:
            pdf.set_font(FONT_CJK, '', 10.5)
            pdf.cell(0, 8, '  ' + clean(text),
                     new_x='LMARGIN', new_y='NEXT', fill=True)
        except Exception:
            pass
        pdf.set_text_color(30, 30, 30)
        pdf.ln(3)

    def hr():
        """分隔线"""
        y = pdf.get_y()
        pdf.set_draw_color(50, 50, 50)
        pdf.set_line_width(0.5)
        pdf.line(10, y, 200, y)
        pdf.ln(3)

    # ── 标题 ──────────────────────────────────────────────
    safe_cell(f"Tech Hot Report  |  {report_date}", size=14, h=12)
    hr()

    # ── 解析 Markdown ─────────────────────────────────────
    lines = md_content.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1

        if not line or line.startswith('\u2550'):
            continue
        if line.startswith('\U0001F4C5') or line.startswith('TIME') or line.startswith('ARCHIVE'):
            continue

        # 区块标题
        if any(x in line for x in ['\U0001F1E8\U0001F1F3', '\U0001F3E0', '\U0001F30D',  # emoji
                                   'CN ', 'CN]', ' 国内热榜', ' 中文IT', ' 英文科技',
                                   '完整版', '过滤版']):
            section_bar(line)
            continue

        # 脚注/覆盖率
        if any(line.startswith(x) for x in ['\U0001F4C1', '\U0001F4C4', '\U0001F4C8']):
            try:
                pdf.set_font(FONT_CJK, 'I', 8)
                pdf.set_text_color(140, 140, 140)
                pdf.multi_cell(0, 4, clean(line))
            except Exception:
                pass
            pdf.ln(1)
            continue

        if '覆盖率' in line or '\u8986' in line:
            try:
                pdf.set_font(FONT_CJK, 'I', 8)
                pdf.set_text_color(140, 140, 140)
                pdf.multi_cell(0, 4, clean(line))
            except Exception:
                pass
            pdf.ln(1)
            continue

        # 列表项
        if line and line[0].isdigit() and '. ' in line[:6]:
            dot_idx = line.index('. ') + 2
            title = line[dot_idx:].strip()

            meta_parts = []
            link_url = ''
            j = i
            while j < len(lines) and lines[j].startswith('   '):
                sub = lines[j].strip()
                j += 1
                if sub.startswith('\U0001F517'):  # 🔗
                    link_url = sub.replace('\U0001F517', '').strip()
                elif sub.startswith('\U0001F4C5'):  # 📅
                    meta_parts.append(sub.replace('\U0001F4C5', '\u251C\u2500 ').strip())
                elif sub.startswith('\U0001F4CA'):  # 📊
                    meta_parts.append(sub.replace('\U0001F4CA', '\u251C\u2500 ').strip())
                elif sub.startswith('\U0001F916'):  # 🤖
                    meta_parts.append(sub.replace('\U0001F916', '[\u8d44\u7b49] ').strip())
                elif sub.startswith('\u2705') or sub.startswith('\u26a0') or sub.startswith('\U0001F50D'):
                    meta_parts.append(sub)

            # 标题
            try:
                pdf.set_font(FONT_CJK, '', 10)
                pdf.set_text_color(15, 15, 15)
                pdf.multi_cell(0, 5.5, '- ' + clean(title))
            except Exception:
                pass

            # meta（每项都 clean，避免残留 emoji）
            if meta_parts:
                meta_str = '  '.join(clean(p) for p in meta_parts if clean(p))
                if meta_str:
                    try:
                        pdf.set_font(FONT_CJK, '', 8.5)
                        pdf.set_text_color(90, 90, 90)
                        pdf.multi_cell(0, 4.5, meta_str)
                    except Exception:
                        pass

            # URL（可点击）
            if link_url:
                pdf.ln()  # 字体切换保护
                # 提取纯 URL
                url_match = re.search(r'https?://[^\s<>"{}|\\^`\[\]]+', link_url)
                if not url_match:
                    # 手动提取 http URL
                    idx = link_url.find('http')
                    if idx >= 0:
                        rest = link_url[idx:]
                        end = min(len(rest), 200)
                        url_match = re.search(r'https?://[^\s<>"{}|\\^`\[\]]+', rest[:end])
                if url_match:
                    raw_url = url_match.group(0)[:200]
                    try:
                        y0 = pdf.get_y()
                        pdf.set_font('Helvetica', '', 8)
                        pdf.set_text_color(0, 80, 200)
                        # 蓝色 URL 文本
                        pdf.cell(0, 4.5, raw_url, new_x='LMARGIN', new_y='NEXT')
                        y1 = pdf.get_y()
                        # 可点击超链接
                        pdf.link(10, y0, 190, max(y1 - y0, 4.5), raw_url)
                    except Exception:
                        pass

            pdf.ln(2)
            i = j
            continue

        # 普通文本
        if line:
            try:
                pdf.set_font(FONT_CJK, '', 9.5)
                pdf.set_text_color(55, 55, 55)
                pdf.multi_cell(0, 5, clean(line))
            except Exception:
                pass

    # ── 页脚 ──────────────────────────────────────────────
    pdf.ln(8)
    y = pdf.get_y()
    pdf.set_draw_color(210, 210, 210)
    pdf.set_line_width(0.3)
    pdf.line(10, y, 200, y)
    pdf.ln(3)
    try:
        pdf.set_font(FONT_CJK, '', 8)
        pdf.set_text_color(170, 170, 170)
        pdf.cell(0, 5,
                 f"Generated by OpenClaw Tech Hot Reporter  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                 new_x='LMARGIN', new_y='NEXT', align='C')
    except Exception:
        pass

    try:
        pdf.output(output_path)
        print(f"PDF generated: {output_path}")
        return True
    except Exception as e:
        print(f"PDF error: {e}")
        return False


def build_summary():
    lines = []
    if os.path.exists(SUMMARY_PATH):
        with open(SUMMARY_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        useful = [l for l in content.split("\n")
                  if l.strip() and not l.startswith('\u2550')]
        lines.extend(useful[:20])
    en_path = f"{SKILL_DIR}/hot_reports/english_news_traced.json"
    if os.path.exists(en_path):
        with open(en_path) as f:
            d = json.load(f)
        items = d.get("items", [])
        lines.append(f"\u300c {len(items)} \u6761\u82f1\u6587\u70ed\u70b9\u5df2\u4fe1\u6e90\u8ffd\u6eaf")
    return "\n".join(lines)


def main():
    report_date = datetime.now().strftime("%Y-%m-%d %H:%M")
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    pdf_out = f"/tmp/hot_report_{ts}.pdf"

    if not os.path.exists(REPORT_PATH):
        print("report not found, skip")
        return

    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        md_content = f.read()

    ok_pdf = generate_pdf(md_content, pdf_out, report_date)

    summary = build_summary()
    print(f"summary len: {len(summary)}")
    if len(summary) <= MARKDOWN_LIMIT:
        ok = send_markdown(summary)
        print(f"{'OK' if ok else 'FAIL'} markdown")

    if ok_pdf:
        ok = send_file(pdf_out)
        print(f"{'OK' if ok else 'FAIL'} PDF")
    else:
        ok = send_file(REPORT_PATH)
        print(f"{'OK' if ok else 'FAIL'} MD fallback")


if __name__ == "__main__":
    main()
