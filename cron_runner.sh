#!/bin/bash
# 热榜定时任务完整管线
# cron: 每天 09:00 / 12:00 / 16:00 / 20:00
#
# 管线步骤：
#   1. run_fetch.py              → 抓取4平台热榜
#   2. filtered_analyze.py       → 全量版 + 过滤版报告
#   3. auto_search.py            → 国内条目可信信源追溯
#   4. fetch_english_news.py      → 中英文 RSS 抓取
#   5. trace_english_news.py      → 英文条目信源追溯
#   6. generate_final_report.py  → 整合所有报告
#   7. push_wecom.py            → 推送企业微信

SKILL_DIR="/Users/pegionfish/.openclaw/workspace/skills/daily-hot-aggregator"
LOG_FILE="${SKILL_DIR}/hot_reports/cron.log"

log() {
  echo "[$(date '+%Y-%m-%d %H:%M')] $1" >> "$LOG_FILE"
}

log "=== 开始定时任务 ==="

# ── 步骤1：抓取 ──────────────────────────────────────────
log "[1/7] 抓取热榜..."
cd "$SKILL_DIR"
python3 run_fetch.py >> "$LOG_FILE" 2>&1
if [ $? -ne 0 ]; then
  log "抓取失败，退出"
  exit 1
fi

# ── 步骤2：分析 ──────────────────────────────────────────
log "[2/7] 生成分析报告..."
python3 filtered_analyze.py full > /tmp/hot_summary_full.txt 2>&1
python3 filtered_analyze.py filtered > /tmp/hot_summary_filtered.txt 2>&1

# ── 步骤3：国内条目信源追溯 ──────────────────────────────
log "[3/7] 搜索国内可信信源..."
python3 auto_search.py >> "$LOG_FILE" 2>&1

# ── 步骤4：英文热点 ─────────────────────────────────────
log "[4/7] 抓取英文热点..."
python3 fetch_english_news.py >> "$LOG_FILE" 2>&1

# ── 步骤5：英文信源追溯 ─────────────────────────────────
log "[5/7] 追溯英文信源..."
python3 trace_english_news.py >> "$LOG_FILE" 2>&1

# ── 步骤6：生成最终整合报告 ─────────────────────────────
log "[6/7] 生成最终报告..."
python3 generate_final_report.py > /tmp/hot_final_report.md 2>&1
log "最终报告已保存 ($(wc -l < /tmp/hot_final_report.md) 行)"

# ── 步骤7：推送企业微信 ─────────────────────────────────
log "[7/7] 推送企业微信..."
python3 push_wecom.py >> "$LOG_FILE" 2>&1

# ── 汇总 ────────────────────────────────────────────────
CREDIBLE_COUNT=$(python3 -c "
import json
try:
    with open('${SKILL_DIR}/hot_reports/credible_sources.json') as f:
        d = json.load(f)
    print(sum(len(v) for v in d.get('sources', {}).values()))
except:
    print(0)
" 2>/dev/null)

TECH_ITEMS=$(grep -c "🤖" /tmp/hot_summary_filtered.txt 2>/dev/null || echo "0")
EN_COUNT=$(python3 -c "
import json
try:
    with open('${SKILL_DIR}/hot_reports/english_news_traced.json') as f:
        print(len(json.load(f).get('items', [])))
except:
    print(0)
" 2>/dev/null)

log "国内科技条目: $TECH_ITEMS 条 | 国内信源追溯: $CREDIBLE_COUNT 条 | 英文热点: $EN_COUNT 条"
log "=== 定时任务完成 ==="
echo "" >> "$LOG_FILE"
