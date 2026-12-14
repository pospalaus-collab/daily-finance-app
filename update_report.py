"""daily-finance-app: 全球金融市场涨跌 + 大异动信息平台。

定位：只呈现数据（价格、涨跌幅、异动榜），不做解读、不给投资建议。
数据源：Yahoo Finance（经 yfinance 拉取），无需 API Key，免费。

行为：
- 8 个固定标的（美股指数、热门股、加密货币、黄金期货），标的清单不变。
- 每个标的最多重试 3 次；拉不到的标的不会被悄悄跳过，而是记入
  failures，并在页面上标红展示，同时写进当日 JSON。
- 涨跌幅绝对值 >= 3% 的标的进入「今日异动榜」。
- 每次运行生成 index.html，并把当日完整数据存入 data/YYYY-MM-DD.json
  做历史档案。
- 全部标的都失败时以非零退出码结束，让 Actions 明确报红。
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yfinance as yf

# 标的清单：保持原有 8 个不变（Aust 2026-12-14 定：B档不做，不加新标的）。
SYMBOLS = {
    "^GSPC": "标普500",
    "^IXIC": "纳斯达克",
    "BTC-USD": "比特币",
    "ETH-USD": "以太坊",
    "NVDA": "英伟达",
    "TSLA": "特斯拉",
    "AAPL": "苹果",
    "GC=F": "黄金期货",
}

MOVER_THRESHOLD_PCT = 3.0
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5


def compute_change_pct(prev_close: float, curr_close: float) -> float:
    """纯函数：由前收、现价算涨跌幅（%），可单元测试，不碰网络。"""
    if prev_close == 0:
        raise ValueError("prev_close must not be zero")
    return round((curr_close - prev_close) / prev_close * 100, 2)


def is_mover(change_pct: float, threshold: float = MOVER_THRESHOLD_PCT) -> bool:
    """纯函数：涨跌幅绝对值达到阈值即为大异动。"""
    return abs(change_pct) >= threshold


def fetch_symbol(symbol: str) -> tuple[float, float]:
    """拉一个标的最近 2 个交易日的收盘价，失败重试，最多 3 次。"""
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            hist = yf.Ticker(symbol).history(period="2d")
            if len(hist) < 2:
                raise ValueError(f"only {len(hist)} rows returned")
            closes = hist["Close"]
            return float(closes.iloc[-2]), float(closes.iloc[-1])
        except Exception as exc:  # noqa: BLE001 - 重试需要兜底所有异常
            last_error = exc
            print(f"[{symbol}] attempt {attempt}/{MAX_RETRIES} failed: {exc}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"{symbol} failed after {MAX_RETRIES} attempts") from last_error


def get_market_data() -> dict:
    """抓全部标的。成功与失败分开记录，失败不再静默跳过。"""
    items: list[dict] = []
    failures: list[dict] = []
    for symbol, name in SYMBOLS.items():
        try:
            prev_close, curr_close = fetch_symbol(symbol)
            change = compute_change_pct(prev_close, curr_close)
            items.append(
                {
                    "symbol": symbol,
                    "name": name,
                    "price": round(curr_close, 2),
                    "change_pct": change,
                    "mover": is_mover(change),
                }
            )
        except Exception as exc:  # noqa: BLE001 - 单个标的失败不中断整批
            failures.append({"symbol": symbol, "name": name, "error": str(exc)})
            print(f"[{symbol}] {name} failed: {exc}")
    return {"items": items, "failures": failures}


def render_html(report: dict, generated_at: str) -> str:
    """由数据渲染 index.html：异动榜 + 核心观测站 + 失败标红。"""
    items = report["items"]
    failures = report["failures"]
    movers = [i for i in items if i["mover"]]

    def mover_card(m: dict) -> str:
        color = "text-green-400" if m["change_pct"] > 0 else "text-red-400"
        arrow = "▲" if m["change_pct"] > 0 else "▼"
        return (
            f'<div class="p-4 bg-gray-800 rounded-xl mb-3 border-l-4 border-yellow-500">'
            f'<div class="flex justify-between items-center">'
            f'<span class="text-lg font-bold text-white">{m["name"]}</span>'
            f'<span class="{color} font-mono font-bold">{arrow} {m["change_pct"]}%</span>'
            f"</div>"
            f'<p class="text-gray-400 text-sm">当前价格: ${m["price"]}</p>'
            f"</div>"
        )

    def grid_cell(i: dict) -> str:
        color = "text-green-400" if i["change_pct"] > 0 else "text-red-400"
        return (
            f'<div class="bg-gray-800 p-3 rounded-lg text-sm border border-gray-700">'
            f"<b>{i['name']}</b><br/>"
            f'<span class="{color}">{i["change_pct"]}%</span></div>'
        )

    def failure_row(f: dict) -> str:
        return (
            f'<div class="p-3 bg-red-950 rounded-lg mb-2 border border-red-800 text-sm">'
            f'<b class="text-red-300">{f["name"]}（{f["symbol"]}）数据拉取失败</b>'
            f'<p class="text-red-400/80 text-xs mt-1">{f["error"]}</p></div>'
        )

    movers_html = "".join(mover_card(m) for m in movers) or (
        '<p class="text-gray-500 italic">今日市场暂无剧烈波动</p>'
    )
    failures_html = ""
    if failures:
        failures_html = (
            '<section class="mb-6"><h2 class="text-xl font-semibold mb-4">'
            "⚠️ 数据拉取失败</h2>"
            + "".join(failure_row(f) for f in failures)
            + "</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>全球金融异动 · 每日数据</title>
<script src="https://cdn.tailwindcss.com"></script>
<style>body {{ background-color: #111827; }}</style>
</head>
<body class="p-4 text-gray-200">
<div class="max-w-md mx-auto">
<header class="mb-8 mt-4 text-center">
<h1 class="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-yellow-400 to-orange-500">全球金融异动</h1>
<p class="text-gray-500 mt-2">更新时间: {generated_at} · 数据来源: Yahoo Finance</p>
<p class="text-gray-600 text-xs mt-1">信息平台，仅呈现市场涨跌数据，不做解读，不构成投资建议。</p>
</header>
<section class="mb-6">
<h2 class="text-xl font-semibold mb-4">🔥 今日异动榜（涨跌幅 ≥ {MOVER_THRESHOLD_PCT:.0f}%）</h2>
{movers_html}
</section>
{failures_html}
<section>
<h2 class="text-xl font-semibold mb-4">📊 核心观测站</h2>
<div class="grid grid-cols-2 gap-3">
{"".join(grid_cell(i) for i in items)}
</div>
</section>
</div>
</body>
</html>
"""


def save_history(report: dict, generated_at: str) -> Path:
    """把当日完整数据（含失败记录）存档到 data/YYYY-MM-DD.json。"""
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    date_str = generated_at[:10]
    path = data_dir / f"{date_str}.json"
    path.write_text(
        json.dumps({"generated_at": generated_at, **report}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def main() -> int:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    report = get_market_data()
    Path("index.html").write_text(
        render_html(report, generated_at), encoding="utf-8"
    )
    history_path = save_history(report, generated_at)
    ok = len(report["items"])
    failed = len(report["failures"])
    print(f"done: {ok} ok, {failed} failed, history -> {history_path}")
    if ok == 0:
        print("ERROR: all symbols failed, see failures above")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
