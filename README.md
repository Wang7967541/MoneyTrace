# 钱寻迹 MoneyTrace

> 本地优先的个人账单管理与消费分析工具 —— 导入微信 / 支付宝账单，自动分类、可视化统计、AI 消费洞察，数据全程留在本地。

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Flet](https://img.shields.io/badge/Flet-1.1.2-00C2A8)
![CI](https://github.com/Wang7967541/MoneyTrace/actions/workflows/ci.yml/badge.svg)
![Tests](https://img.shields.io/badge/tests-156%20passed-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

## 界面预览

<p align="center">
  <img src="docs/screenshots/home.jpg" width="150" alt="首页" />
  <img src="docs/screenshots/bills.jpg" width="150" alt="账单明细" />
  <img src="docs/screenshots/statistics.jpg" width="150" alt="统计分析" />
  <img src="docs/screenshots/add_record.jpg" width="150" alt="记一笔" />
</p>
<p align="center">
  <img src="docs/screenshots/ai.jpg" width="150" alt="AI 分析（对话式）" />
  <img src="docs/screenshots/settings.jpg" width="150" alt="我的" />
  <img src="docs/screenshots/upload.jpg" width="150" alt="账单导入" />
</p>

<p align="center"><sub>首页 · 账单明细 · 统计分析 · 记一笔 ｜ AI 分析 · 我的 · 账单导入</sub></p>

## 简介

MoneyTrace 是一个用 **Python + Flet** 编写的跨端（桌面 / Web / 手机浏览器）个人记账与账单分析应用。它把你从微信、支付宝导出的账单文件整理进本地 SQLite 数据库，提供自动分类、可交互的统计图表，以及**对话式 AI 记账助手**（可用自然语言直接提问账单，也可一键生成消费分析）。所有原始账单与个人数据始终保存在本机，不会上传。

## 功能特性

### 📥 账单导入
- 支持 **微信 / 支付宝** 导出的 `.csv` / `.xlsx` 账单
- 自动识别文件编码、按交易单号去重、字段校验
- 导入有**实时进度**，失败时给出明确原因（解析失败 / 文件失效 / 数据库错误等）
- 导入后自动归类

### ✍️ 快速记账
- 「记一笔」页提供独立的支出 / 收入表单，支持平台、分类、时间、备注
- 可先存为**速记草稿**，事后再一键导入正式账单

### 📄 账单明细
- 按 **年 / 月 / 日** 分组，分组头部为可折叠统计卡（笔数、收入、支出、净额）
- 支持关键词搜索与平台 / 分类 / 时间筛选
- 左滑删除，删除前二次确认

### 📊 统计分析
- **收支直方图 / 折线图**：年 / 月 / 日切换，纵轴按数据自适应，离群高值截断并标注，图表始终"不大不小"
- **收入 / 支出扇形图**：按「时间（12 个月）/ 分类 / 平台」三个维度切换
- 顶部指标卡一览总收入、总支出、净额与笔数

### 🤖 AI 记账助手（对话式 + 账单问答）
- **对话式 AI 助手**：助手气泡、快捷提问与输入框，像聊天一样与账单交互
- **账单问答（RAG 简化版）**：先按问题的时间范围从本地库取数并算好统计，再把**聚合事实**交给模型归纳——金额 / 笔数由数据库计算，避免模型"算错 / 编造"
- **一键生成消费分析**：基于脱敏聚合生成结论与省钱建议
- 默认仅发送聚合统计与商户 / 商品名称，**绝不上传**交易单号、备注、对方账号和精确时间

### 💾 数据管理
- 一键**备份**数据库、导出账单为 CSV / Excel
- 本地 SQLite 存储，数据不出本机

## 技术栈

| 领域 | 选型 |
| --- | --- |
| 语言 | Python 3.10+（开发环境 3.14） |
| 界面 | Flet 1.1.2（Flutter 驱动的跨端 UI，图表用 `flet.canvas` 自绘） |
| 数据处理 | pandas |
| 存储 | SQLite（标准库 `sqlite3`） |
| 文件解析 | chardet（编码识别）、openpyxl（Excel） |
| AI 调用 | 标准库 `urllib` 直连 OpenAI 兼容接口，无重依赖 |
| 账单问答 (RAG) | 结构化检索：问题 → 时间过滤 → SQL 聚合 → 模型归纳，数字来自数据库 |

## 快速开始

### 1. 环境准备

```bash
# 克隆仓库
git clone <your-repo-url>
cd MoneyTrace

# 创建并激活虚拟环境
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

> 开发 / 测试额外依赖：`pip install -r requirements-dev.txt`

### 2. 运行界面

```bash
# 桌面窗口
flet run ui/app.py

# 局域网 Web（默认端口 8552）
flet run --web --host 0.0.0.0 --port 8552 ui/app.py
```

**手机访问**：保持电脑与手机处于同一局域网，双击 `启动手机访问.bat`（会自动检测本机 WLAN IP 并启动 Web 服务），用手机浏览器打开脚本提示的地址即可；也可手动执行上面的 Web 命令后访问 `http://<电脑IP>:8552/`。

### 3. 命令行用法（CLI）

```bash
# 导入微信账单（默认平台）
python main.py "./微信支付账单流水.xlsx"

# 导入支付宝账单
python main.py "./支付宝账单.csv" --platform alipay

# 输出统计报表（可叠加日期 / 平台筛选）
python main.py --report
python main.py --report --start 2026-09-01 --end 2026-10-31 --platform wechat

# 为历史账单补分类 / 重算全部分类
python main.py --classify
python main.py --reclassify

# 调用模型生成消费分析（需先配置 AI_API_KEY）
python main.py --ai

# 备份数据库 / 导出账单
python main.py --backup
python main.py --export xlsx
python main.py --export csv --start 2026-09-01 --end 2026-10-31
```

## AI 配置（可选）

AI 分析为可选功能，未配置时应用其余部分均可正常使用。

```bash
# 复制模板并按需填写
cp .env.example .env
```

在 `.env` 中填入（以 DeepSeek 为例，任何 OpenAI 兼容接口均可）：

```ini
AI_BASE_URL=https://api.deepseek.com/v1
AI_API_KEY=你的密钥
AI_MODEL=deepseek-chat
AI_TIMEOUT=60
# false 时只发送聚合统计，不发送商户 / 商品名称（更注重隐私）
AI_SEND_MERCHANT_DETAILS=true
```

> `.env` 已被 `.gitignore` 忽略，密钥不会被提交。

## 隐私与数据安全

- 所有账单与个人数据存于本地 `data/` 下的 SQLite 数据库，**不上传**。
- `.env`、`data/*.db`、备份（`data/backups/`）与导出（`data/exports/`）均在 `.gitignore` 中，不会被提交。
- AI 分析只发送**聚合统计**（可选附带商户 / 商品名称），不发送交易单号、备注、对方账号与精确交易时间。

## 项目结构

```
MoneyTrace/
├── main.py                # 命令行入口（导入 / 报表 / 分类 / AI / 备份 / 导出）
├── ui/                    # Flet 界面
│   ├── app.py             # 应用外壳、导航与响应式布局
│   ├── components/        # 通用组件与配色
│   └── pages/             # 各页面：首页 / 账单 / 导入 / 记一笔 / 统计 / 我的 / AI 分析
├── service/               # 业务服务：账单导入、统计、资产、AI
├── core/
│   ├── parser/            # 微信 / 支付宝账单解析器
│   ├── classifier/        # 本地规则分类器与统计计算
│   └── ai/                # 提示词构建、OpenAI 兼容客户端、账单问答 (RAG)
├── database/              # SQLite 数据访问层（建表 / 迁移 / 查询）
├── utils/                 # 配置、导出、异常定义
├── tests/                 # pytest 单元测试
├── assets/                # 图标等静态资源
├── requirements.txt
├── requirements-dev.txt
└── 启动手机访问.bat        # Windows 一键启动局域网 Web 服务
```

## 测试

```bash
pytest -q
```

当前共有 **150** 个单元测试，覆盖账单解析、去重入库、分类器、统计服务、资产计算、导出、AI 适配与各 UI 页面的构建。

## 说明 / 局限

- 界面仍在持续打磨中（视觉风格会继续优化）。
- 目前以桌面 / Web / 手机浏览器运行；APK 打包尚未完成（需 Flutter + Android SDK 工具链）。

## 许可证

本项目采用 [MIT License](LICENSE) 开源。Copyright © 2026 王博。