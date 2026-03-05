#!/usr/bin/env python3
"""合并去重评分模块

将多个抓取源的文章合并、去重、评分。

评分公式:
final_score = (
    base_score +           # 来源优先级 (0-30)
    engagement_score +     # 互动数据 (0-40)
    freshness_score +      # 时间衰减 (0-20)
    topic_bonus +          # 主题匹配 (0-10)
    history_penalty        # 历史惩罚 (-∞ to 0)
)

去重策略:
1. URL 去重（精确匹配）
2. 标题相似度去重（85% 以上视为重复）
"""

import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from difflib import SequenceMatcher
from typing import Any


def calculate_score(article: dict, history: dict) -> float:
    """计算文章评分

    Args:
        article: 文章数据
        history: 历史记录，包含 urls 和 titles

    Returns:
        计算后的评分
    """
    # 1. 基础分：来源优先级
    base_score = 30 if article.get("priority", False) else 15

    # 2. 互动数据分
    engagement_score = min(article.get("engagement", 0), 40)

    # 3. 新鲜度分：时间衰减
    freshness_score = 5  # 默认最低分
    published_at = article.get("published_at")
    if published_at:
        try:
            if isinstance(published_at, str):
                pub_date = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            else:
                pub_date = published_at

            # 确保有 timezone 信息
            if pub_date.tzinfo is None:
                pub_date = pub_date.replace(tzinfo=timezone.utc)

            now = datetime.now(timezone.utc)
            age_hours = (now - pub_date).total_seconds() / 3600

            if age_hours <= 24:
                freshness_score = 20
            elif age_hours <= 48:
                freshness_score = 15
            elif age_hours <= 72:
                freshness_score = 10
            else:
                freshness_score = 5
        except (ValueError, TypeError):
            freshness_score = 5

    # 4. 主题加分：每个主题 +3，最高 10
    topics = article.get("topics", [])
    topic_bonus = min(len(topics) * 3, 10)

    # 5. 历史惩罚：URL 或标题在历史中 = -50
    history_penalty = 0
    url = article.get("url", "")
    title = article.get("title", "")

    history_urls = history.get("urls", {})
    history_titles = history.get("titles", {})

    if url in history_urls:
        history_penalty -= 50

    # 检查标题是否在历史中（使用相似度）
    if title:
        for hist_title in history_titles.keys():
            similarity = SequenceMatcher(None, title.lower(), hist_title.lower()).ratio()
            if similarity >= 0.85:
                history_penalty -= 50
                break

    # 计算最终评分
    final_score = base_score + engagement_score + freshness_score + topic_bonus + history_penalty

    return final_score


def deduplicate(articles: list) -> list:
    """去重

    策略：
    1. URL 去重（精确匹配），保留高分
    2. 标题相似度去重（85% 以上视为重复）

    Args:
        articles: 文章列表（已按评分排序）

    Returns:
        去重后的文章列表
    """
    if not articles:
        return []

    # 首先按评分降序排序
    sorted_articles = sorted(articles, key=lambda x: x.get("score", 0), reverse=True)

    # 1. URL 去重
    seen_urls = set()
    url_deduped = []

    for article in sorted_articles:
        url = article.get("url", "")
        if url not in seen_urls:
            seen_urls.add(url)
            url_deduped.append(article)

    # 2. 标题相似度去重
    result = []
    seen_titles = []

    for article in url_deduped:
        title = article.get("title", "")
        is_duplicate = False

        for seen_title in seen_titles:
            similarity = SequenceMatcher(None, title.lower(), seen_title.lower()).ratio()
            if similarity >= 0.85:
                is_duplicate = True
                break

        if not is_duplicate:
            seen_titles.append(title)
            result.append(article)

    return result


def merge_and_score(data: dict, history: dict) -> dict:
    """合并、去重、评分

    Args:
        data: 包含 articles 列表的数据
        history: 历史记录

    Returns:
        合并后的结果，包含：
        - articles: 去重评分后的文章列表
        - total: 文章总数
        - merged_at: 合并时间
    """
    articles = data.get("articles", [])

    # 1. 计算评分
    scored_articles = []
    for article in articles:
        scored_article = article.copy()
        # 如果没有预设的 score，则计算
        if "score" not in scored_article:
            scored_article["score"] = calculate_score(article, history)
        scored_articles.append(scored_article)

    # 2. 去重
    deduped_articles = deduplicate(scored_articles)

    # 3. 按评分排序（降序）
    sorted_articles = sorted(deduped_articles, key=lambda x: x.get("score", 0), reverse=True)

    # 4. 构建结果
    result = {
        "articles": sorted_articles,
        "total": len(sorted_articles),
        "merged_at": datetime.now(timezone.utc).isoformat()
    }

    return result


def main():
    """命令行入口"""
    import argparse

    parser = argparse.ArgumentParser(description="合并去重评分模块")
    parser.add_argument(
        "--input", "-i",
        help="输入 JSON 文件路径（包含多个源的文章）"
    )
    parser.add_argument(
        "--history", "-H",
        help="历史记录 JSON 文件路径"
    )
    parser.add_argument(
        "--output", "-o",
        help="输出 JSON 文件路径"
    )

    args = parser.parse_args()

    # 读取输入数据
    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        # 从 stdin 读取
        data = json.load(sys.stdin)

    # 读取历史记录
    history = {}
    if args.history:
        history_path = Path(args.history)
        if history_path.exists():
            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)

    # 合并、去重、评分
    result = merge_and_score(data, history)

    # 输出结果
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"结果已保存到 {args.output}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
