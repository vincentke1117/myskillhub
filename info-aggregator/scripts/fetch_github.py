#!/usr/bin/env python3
"""GitHub 抓取模块

使用 GitHub API 获取 Releases 和 Trending。
"""

import requests
import json
import argparse
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# GitHub API 基础 URL
GITHUB_API_BASE = "https://api.github.com"


def parse_github_date(date_str: str) -> Optional[datetime]:
    """解析 GitHub API 返回的日期字符串"""
    if not date_str:
        return None
    try:
        # GitHub API 返回 ISO 8601 格式: 2026-03-05T12:00:00Z
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def fetch_releases(repo: str, hours: int = 168) -> List[Dict[str, Any]]:
    """
    获取指定仓库的 Releases

    Args:
        repo: 仓库名称，格式为 owner/repo
        hours: 时间窗口（小时）

    Returns:
        Release 列表
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    releases = []

    try:
        url = f"{GITHUB_API_BASE}/repos/{repo}/releases"
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "info-aggregator/1.0"
        }

        logger.info(f"Fetching releases for {repo}...")
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        data = response.json()

        for release in data:
            # 跳过草稿和预发布
            if release.get("draft", False):
                continue

            # 时间过滤
            published_at = release.get("published_at")
            pub_date = parse_github_date(published_at)

            if pub_date and pub_date < cutoff:
                continue

            release_info = {
                "id": str(release.get("id", "")),
                "tag_name": release.get("tag_name", ""),
                "name": release.get("name") or release.get("tag_name", "Untitled"),
                "url": release.get("html_url", ""),
                "body": (release.get("body") or "")[:500],
                "published_at": pub_date.isoformat() if pub_date else None,
                "repo": repo,
                "prerelease": release.get("prerelease", False)
            }
            releases.append(release_info)

        logger.info(f"Fetched {len(releases)} releases from {repo}")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching releases for {repo}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error for {repo}: {e}")

    return releases


def fetch_trending(languages: List[str] = None, hours: int = 24) -> List[Dict[str, Any]]:
    """
    获取 GitHub Trending

    注意: GitHub 没有官方的 Trending API，这里使用简化实现。

    Args:
        languages: 语言过滤列表
        hours: 时间窗口（小时）

    Returns:
        Trending 仓库列表
    """
    # 简化实现：返回空列表
    # 实际项目中可以考虑:
    # 1. 使用非官方 API (如 https://api.gitterapp.com/)
    # 2. 爬取 GitHub Trending 页面
    # 3. 使用 GitHub Search API 作为替代

    logger.info("GitHub Trending: simplified implementation, returning empty list")
    return []


def fetch_github(sources: List[Dict], hours: int = 168) -> Dict[str, Any]:
    """
    抓取 GitHub 源

    Args:
        sources: GitHub 源配置列表
        hours: 时间窗口（小时）

    Returns:
        包含 articles 和 metadata 的字典
    """
    articles = []

    for source in sources:
        # 检查是否启用
        if not source.get("enabled", True):
            continue

        source_id = source.get("id", "unknown")
        source_name = source.get("name", source_id)
        source_type = source.get("type", "github")
        priority = source.get("priority", False)
        topics = source.get("topics", [])

        try:
            if source_type == "github":
                # 处理 GitHub Releases
                repos = source.get("repos", [])

                if not repos:
                    logger.warning(f"Source {source_id} has no repos, skipping")
                    continue

                for repo in repos:
                    releases = fetch_releases(repo, hours=hours)

                    for release in releases:
                        article = {
                            "id": f"github-{repo}-{release.get('tag_name', '')}",
                            "title": f"{repo}: {release.get('name', 'Untitled')}",
                            "url": release.get("url", ""),
                            "summary": release.get("body", ""),
                            "source": source_name,
                            "source_id": source_id,
                            "source_type": "github",
                            "priority": priority,
                            "topics": topics,
                            "published_at": release.get("published_at"),
                            "repo": repo,
                            "tag_name": release.get("tag_name"),
                            "prerelease": release.get("prerelease", False)
                        }
                        articles.append(article)

            elif source_type == "github-trending":
                # 处理 GitHub Trending
                languages = source.get("languages", [])
                trending = fetch_trending(languages, hours=hours)

                for item in trending:
                    article = {
                        "id": f"trending-{item.get('full_name', '')}",
                        "title": item.get("full_name", "Untitled"),
                        "url": item.get("html_url", ""),
                        "summary": item.get("description", ""),
                        "source": source_name,
                        "source_id": source_id,
                        "source_type": "github-trending",
                        "priority": priority,
                        "topics": topics,
                        "published_at": datetime.now(timezone.utc).isoformat()
                    }
                    articles.append(article)

        except Exception as e:
            logger.error(f"Error processing source {source_id}: {e}")

    return {
        "articles": articles,
        "total": len(articles),
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch GitHub releases and trending")
    parser.add_argument("--config", type=Path, default=Path("config/defaults/sources.json"),
                        help="Config file path")
    parser.add_argument("--hours", type=int, default=168,
                        help="Time window in hours (default: 168 = 7 days)")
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

    # 过滤 GitHub 源 (包括 github 和 github-trending 类型)
    github_sources = [
        s for s in config.get("sources", [])
        if s.get("type") in ("github", "github-trending")
    ]

    # 抓取
    result = fetch_github(github_sources, args.hours)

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
