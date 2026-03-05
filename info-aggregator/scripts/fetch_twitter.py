#!/usr/bin/env python3
"""Twitter 抓取模块

使用 xreach (Agent Reach) 抓取 Twitter 内容，支持账号和列表抓取。
"""

import subprocess
import json
import argparse
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


def run_xreach(query: str) -> Dict[str, Any]:
    """
    调用 xreach 命令执行 Twitter 查询

    Args:
        query: Twitter 搜索查询字符串

    Returns:
        包含推文列表的字典
    """
    try:
        result = subprocess.run(
            ["xreach", "--query", query, "--json"],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            logger.error(f"xreach command failed: {result.stderr}")
            return {"tweets": [], "error": result.stderr}

        # 解析 JSON 输出
        output = result.stdout.strip()
        if not output:
            return {"tweets": []}

        data = json.loads(output)

        # 如果返回的直接是列表，包装成字典
        if isinstance(data, list):
            return {"tweets": data}

        return data

    except subprocess.TimeoutExpired:
        logger.error(f"xreach command timed out for query: {query}")
        return {"tweets": [], "error": "timeout"}
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse xreach output: {e}")
        return {"tweets": [], "error": f"json_parse_error: {e}"}
    except FileNotFoundError:
        logger.error("xreach command not found. Please install Agent Reach.")
        return {"tweets": [], "error": "xreach_not_found"}
    except Exception as e:
        logger.error(f"Unexpected error running xreach: {e}")
        return {"tweets": [], "error": str(e)}


def fetch_twitter(sources: List[Dict], hours: int = 24) -> Dict[str, Any]:
    """
    抓取 Twitter 源

    Args:
        sources: Twitter 源配置列表，支持 accounts 和 lists
        hours: 时间窗口（小时）

    Returns:
        包含 articles 和 metadata 的字典
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    articles = []

    for source in sources:
        # 检查是否启用
        if not source.get("enabled", True):
            logger.debug(f"Source {source.get('id')} is disabled, skipping")
            continue

        source_id = source.get("id", "unknown")
        source_name = source.get("name", source_id)
        priority = source.get("priority", False)
        topics = source.get("topics", [])

        # 抓取账号
        accounts = source.get("accounts", [])
        for account in accounts:
            # 移除 @ 前缀（如果有）
            username = account.lstrip("@")

            if not username:
                continue

            logger.info(f"Fetching tweets from @{username}...")

            # 构建查询：from:username
            query = f"from:{username}"

            result = run_xreach(query)
            tweets = result.get("tweets", [])

            for tweet in tweets:
                article = _process_tweet(
                    tweet, source_id, source_name, priority, topics, cutoff
                )
                if article:
                    articles.append(article)

            logger.info(f"Fetched {len(tweets)} tweets from @{username}")

        # 抓取列表
        lists = source.get("lists", [])
        for list_id in lists:
            if not list_id:
                continue

            logger.info(f"Fetching tweets from list {list_id}...")

            # 构建查询：list:list_id
            query = f"list:{list_id}"

            result = run_xreach(query)
            tweets = result.get("tweets", [])

            for tweet in tweets:
                article = _process_tweet(
                    tweet, source_id, source_name, priority, topics, cutoff
                )
                if article:
                    articles.append(article)

            logger.info(f"Fetched {len(tweets)} tweets from list {list_id}")

    return {
        "articles": articles,
        "total": len(articles),
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


def _process_tweet(
    tweet: Dict,
    source_id: str,
    source_name: str,
    priority: bool,
    topics: List[str],
    cutoff: datetime
) -> Optional[Dict[str, Any]]:
    """
    处理单条推文

    Args:
        tweet: 推文数据
        source_id: 源ID
        source_name: 源名称
        priority: 是否优先
        topics: 主题列表
        cutoff: 时间截止点

    Returns:
        处理后的文章字典，如果不符合条件则返回 None
    """
    # 时间过滤
    created_at = tweet.get("created_at")
    if created_at:
        try:
            # 尝试解析 ISO 格式
            if isinstance(created_at, str):
                pub_date = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            else:
                pub_date = created_at

            if pub_date < cutoff:
                return None
        except (ValueError, TypeError):
            pub_date = None
    else:
        pub_date = None

    return {
        "id": tweet.get("id") or tweet.get("url", ""),
        "title": tweet.get("text", "")[:100],  # 使用前100字符作为标题
        "url": tweet.get("url", ""),
        "summary": tweet.get("text", "")[:500],
        "source": source_name,
        "source_id": source_id,
        "source_type": "twitter",
        "priority": priority,
        "topics": topics,
        "published_at": pub_date.isoformat() if pub_date else None,
        "author": tweet.get("author") or tweet.get("username"),
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch Twitter content via xreach")
    parser.add_argument("--config", type=Path, default=Path("config/defaults/sources.json"),
                        help="Config file path")
    parser.add_argument("--hours", type=int, default=24,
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

    if not config_path.exists():
        logger.error(f"Config file not found: {config_path}")
        return 1

    with open(config_path, encoding="utf-8") as f:
        config = json.load(f)

    # 过滤 Twitter 源
    twitter_sources = [s for s in config.get("sources", []) if s.get("type") == "twitter"]

    if not twitter_sources:
        logger.warning("No Twitter sources found in config")
        print(json.dumps({"articles": [], "total": 0, "fetched_at": datetime.now(timezone.utc).isoformat()}, indent=2))
        return 0

    # 抓取
    result = fetch_twitter(twitter_sources, args.hours)

    # 输出
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {result['total']} articles to {args.output}")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))

    logger.info(f"Total: {result['total']} tweets")
    return 0


if __name__ == "__main__":
    exit(main())
