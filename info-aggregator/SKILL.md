---
name: info-aggregator
description: 统一信息聚合工具，支持多源并行抓取、智能评分和多格式输出
version: 1.0.0
author: Vincent
---

# Info-Aggregator

统一的信息聚合工具，整合多平台内容抓取、智能评分和简报生成。

## 功能概述

- **多源抓取**: RSS, Twitter, YouTube, GitHub, 中文科技媒体
- **并行架构**: ThreadPoolExecutor 并行抓取，速度快
- **智能评分**: 基于规则的评分系统（来源 + 互动 + 时间 + 主题）
- **多格式输出**: Markdown (默认) + JSON
- **AI 简报**: 由 Claude 基于抓取内容生成详细分析

## 快速开始

```bash
# 全量抓取
python scripts/run_pipeline.py

# 指定时间窗口（24小时）
python scripts/run_pipeline.py --hours 24

# 只抓取特定源
python scripts/run_pipeline.py --sources rss,twitter

# 禁用某些源
python scripts/run_pipeline.py --disable twitter,reddit

# 指定输出路径
python scripts/run_pipeline.py --output ./my-digest.json

# 生成 Markdown 简报
python scripts/generate_digest.py --input output/2026-03-05-digest.json --output digest.md
```

## 命令详解

### run_pipeline.py - 统一入口

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--config` | 配置目录 | `config/defaults` |
| `--hours` | 时间窗口（小时） | 48 |
| `--sources` | 指定数据源（逗号分隔） | 全部 |
| `--disable` | 禁用数据源（逗号分隔） | 无 |
| `--output, -o` | 输出文件路径 | `output/YYYY-MM-DD-digest.json` |
| `--verbose, -v` | 详细日志 | `false` |
| `--force` | 强制刷新 | `false` |

### generate_digest.py - Markdown 生成

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--input, -i` | 输入 JSON 文件 | 必需 |
| `--output, -o` | 输出 Markdown 文件 | stdout |

## 数据源类型

| 类型 | 抓取方式 | 配置字段 |
|------|----------|----------|
| `rss` | feedparser | `url` |
| `twitter` | Agent Reach (xreach) | `accounts`, `lists` |
| `youtube` | Agent Reach (yt-dlp) | `channels` |
| `github` | GitHub API | `repos` |
| `github-trending` | - | `languages` |
| `reddit` | Agent Reach | `subreddits` |
| `podcast` | RSSHub | `feeds` |
| `v2ex` | 官方 API | - |
| `huggingface` | 官方 API | - |

## 配置

数据源配置在 `config/defaults/sources.json`，可通过 `config/user/sources.json` 覆盖。

```json
{
  "sources": [
    {
      "id": "bestblogs-zh",
      "type": "rss",
      "name": "BestBlogs 中文",
      "url": "https://www.bestblogs.dev/zh/feeds/rss?timeFilter=1d&minScore=80",
      "enabled": true,
      "priority": true,
      "topics": ["cn-tech", "ai"]
    },
    {
      "id": "my-twitter",
      "type": "twitter",
      "name": "My Twitter",
      "accounts": ["@user1", "@user2"],
      "lists": ["123456789"],
      "enabled": true,
      "topics": ["ai-twitter"]
    }
  ]
}
```

## 目录结构

```
info-aggregator/
├── SKILL.md                    # 本文档
├── config/
│   ├── defaults/               # 默认配置
│   │   ├── sources.json        # 数据源定义
│   │   └── topics.json          # 主题分类
│   ├── schema.json             # 配置验证
│   └── user/                   # 用户配置（覆盖默认）
├── scripts/
│   ├── run_pipeline.py         # 统一入口
│   ├── fetch_rss.py            # RSS 抓取
│   ├── fetch_twitter.py        # Twitter 抓取
│   ├── fetch_youtube.py        # YouTube 抓取
│   ├── fetch_github.py         # GitHub 抓取
│   ├── merge_sources.py        # 合并去重评分
│   └── generate_digest.py      # Markdown 生成
├── tests/                      # 测试文件
├── output/                     # 输出目录
└── requirements.txt            # Python 依赖
```

## 评分系统

| 评分项 | 范围 | 说明 |
|--------|------|------|
| base_score | 15-30 | priority=true 得 30 分，否则 15 分 |
| engagement_score | 0-40 | 从互动数据获取，上限 40 |
| freshness_score | 5-20 | 24h内=20, 48h内=15, 72h内=10, 其他=5 |
| topic_bonus | 0-10 | 每个主题 +3 分，最高 10 分 |
| history_penalty | -50 | URL 或标题在历史中则 -50 |

## 去重策略

1. **URL 去重**: 精确匹配，保留高分的文章
2. **标题相似度去重**: 85% 以上相似度视为重复

## AI 简报生成

1. 运行 `python scripts/run_pipeline.py` 生成 JSON 输出
2. 运行 `python scripts/generate_digest.py` 生成 Markdown 简报
3. 将 Markdown 内容发给 Claude，说 "帮我生成详细简报"
4. Claude 会分析内容并生成详细的 AI 简报

## 使用示例

### 示例 1: 生成每日 AI 资讯简报

```bash
# 抓取 AI 相关内容（24小时）
python scripts/run_pipeline.py --hours 24 --sources rss,github,twitter

# 生成 Markdown 简报
python scripts/generate_digest.py -i output/2026-03-05-digest.json -o daily-ai.md
```

### 示例 2: 只抓取 GitHub 趋势

```bash
python scripts/run_pipeline.py --sources github-trending --hours 24
```

### 示例 3: 禁用 Twitter 和 Reddit

```bash
python scripts/run_pipeline.py --disable twitter,reddit
```

### 示例 4: 调试模式

```bash
python scripts/run_pipeline.py --verbose --hours 1
```

## 更新日志

### v1.0.0 (2026-03-05)
- 初始版本
- 支持 RSS/Twitter/YouTube/GitHub 抓取
- 并行 Pipeline 架构
- 智能评分系统
- Markdown 输出
- 30 个测试用例全部通过
