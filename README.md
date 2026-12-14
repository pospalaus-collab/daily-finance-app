# daily-finance-app

![Daily Finance Update](https://github.com/pospalaus-collab/daily-finance-app/actions/workflows/main.yml/badge.svg)

全球金融市场涨跌与大异动的信息平台，每天自动更新一次。

## 这是什么

一个每天自动抓取全球金融市场数据的静态页面：

- **核心观测站**：8 个固定标的的当日价格与涨跌幅（标普 500、纳斯达克、比特币、以太坊、英伟达、特斯拉、苹果、黄金期货）。
- **今日异动榜**：涨跌幅绝对值 ≥ 3% 的标的单独列出。
- **失败标红**：某个标的数据拉不到时，页面上红字标出，不悄悄跳过。

**定位**：信息平台，只呈现数据。不做解读、不分析原因、不构成投资建议。

## 数据来源

Yahoo Finance（经开源库 [yfinance](https://github.com/ranaroussi/yfinance) 拉取），免费，无需 API Key。

## 怎么跑

每天北京时间 08:30 由 GitHub Actions 自动运行（`.github/workflows/main.yml`），更新 `index.html` 并把当日数据存档到 `data/YYYY-MM-DD.json`。也可以在 Actions 页点 **Run workflow** 手动触发一次。

本地跑：

```bash
pip install -r requirements.txt
python -m unittest test_update_report.py -v   # 单元测试（不碰网络）
python update_report.py                       # 生成 index.html + data/当日.json
```

## 可靠性设计

- 每个标的失败重试 3 次（间隔递增），仍失败则记入失败清单并在页面标红；
- 依赖锁定在 `requirements.txt`（yfinance==1.8.0），避免上游升级悄悄改行为；
- 全部标的都失败时脚本以非零退出码结束，Actions 明确报红；
- 每天的完整数据（含失败记录）存档在 `data/`，可回溯。

## 在线查看

GitHub Pages：https://pospalaus-collab.github.io/daily-finance-app/
