#!/usr/bin/env python3
"""RSS 抓取模块

使用 feedparser 抓取 RSS 源，支持时间过滤。
"""

import feedparser
import json
import argparse
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


def parse_date(date_obj) -> Optional[datetime]:
    """解析日期对象为 datetime"""
    if date_obj is None:
        return None

    # feedparser 返回 time.struct_time
    if hasattr(date_obj, 'tm_year'):
        return datetime(*date_obj[:6], tzinfo=timezone.utc)

    # 已经是 datetime
    if isinstance(date_obj, datetime):
        if date_obj.tzinfo is None:
            return date_obj.replace(tzinfo=timezone.utc)
        return date_obj

    return None


def fetch_rss(sources: List[Dict], hours: int = 48) -> Dict[str, Any]:
    """
    抓取 RSS 源

    Args:
        sources: RSS 源配置列表
        hours: 时间窗口（小时）

    Returns:
        包含 articles 和 metadata 的字典
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    articles = []

    for source in sources:
        # 检查是否启用
        if not source.get("enabled", True):
            continue

        try:
            source_id = source.get("id", "unknown")
            source_name = source.get("name", source_id)
            url = source.get("url", "")
            priority = source.get("priority", False)
            topics = source.get("topics", [])

            if not url:
                logger.warning(f"Source {source_id} has no URL, skipping")
                continue

            logger.info(f"Fetching {source_name}...")
            feed = feedparser.parse(url)

            for entry in feed.entries:
                # 时间过滤
                published = entry.get("published_parsed")
                pub_date = parse_date(published)

                if pub_date and pub_date < cutoff:
                    continue

                article = {
                    "id": entry.get("id") or entry.get("link") or "",
                    "title": entry.get("title", "Untitled"),
                    "url": entry.get("link", ""),
                    "summary": entry.get("summary", "")[:500],
                    "source": source_name,
                    "source_id": source_id,
                    "source_type": "rss",
                    "priority": priority,
                    "topics": topics,
                    "published_at": pub_date.isoformat() if pub_date else None,
                }
                articles.append(article)

            logger.info(f"Fetched {len(feed.entries)} entries from {source_name}")

        except Exception as e:
            logger.error(f"Error fetching {source.get('id', 'unknown')}: {e}")

    return {
        "articles": articles,
        "total": len(articles),
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch RSS feeds")
    parser.add_argument("--config", type=Path, default=Path("config/defaults/sources.json"),
                        help="Config file path")
    parser.add_argument("--hours", type=int, default=48,
                        help="Time window in hours")
    parser.add_argument("--output", "-o", type=Path, default=None,
                        help="Output file path")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Verbose output")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )

    # 加载配置
    config_path = args.config
    if not config_path.exists():
        config_path = Path(__file__).parent.parent / "config" / "defaults" / "sources.json"

    with open(config_path) as f:
        config = json.load(f)

    # 过滤 RSS 源
    rss_sources = [s for s in config.get("sources", []) if s.get("type") == "rss"]

    # 抓取
    result = fetch_rss(rss_sources, args.hours)

    # 输出
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {result['total']} articles to {args.output}")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))

    logger.info(f"Total: {result['total']} articles")


if __name__ == "__main__":
    main()
