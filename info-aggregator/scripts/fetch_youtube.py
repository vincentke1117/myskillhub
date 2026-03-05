#!/usr/bin/env python3
"""YouTube 抓取模块

使用 yt-dlp 抓取 YouTube 频道最新视频，支持时间过滤。
"""

import subprocess
import json
import argparse
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


def run_ytdlp(channel_url: str, hours: int = 48) -> List[Dict]:
    """
    运行 yt-dlp 命令获取频道视频

    Args:
        channel_url: YouTube 频道 URL
        hours: 时间窗口（小时）

    Returns:
        视频信息列表
    """
    # 计算日期过滤
    cutoff_date = datetime.now(timezone.utc) - timedelta(hours=hours)
    dateafter = cutoff_date.strftime("%Y%m%d")

    # 构建 yt-dlp 命令
    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--dump-json",
        "--dateafter", dateafter,
        channel_url
    ]

    logger.debug(f"Running command: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120  # 2 分钟超时
        )

        if result.returncode != 0:
            logger.error(f"yt-dlp failed with return code {result.returncode}")
            logger.error(f"stderr: {result.stderr}")
            return []

        # 解析 JSON 输出（每行一个 JSON 对象）
        videos = []
        for line in result.stdout.strip().split('\n'):
            if line:
                try:
                    video = json.loads(line)
                    videos.append(video)
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse JSON: {e}")
                    continue

        logger.info(f"Fetched {len(videos)} videos from {channel_url}")
        return videos

    except subprocess.TimeoutExpired:
        logger.error(f"yt-dlp timeout for {channel_url}")
        return []
    except FileNotFoundError:
        logger.error("yt-dlp not found. Please install yt-dlp first.")
        return []
    except Exception as e:
        logger.error(f"Error running yt-dlp: {e}")
        return []


def fetch_youtube(sources: List[Dict], hours: int = 48) -> Dict[str, Any]:
    """
    抓取 YouTube 源

    Args:
        sources: YouTube 源配置列表
        hours: 时间窗口（小时）

    Returns:
        包含 articles 和 metadata 的字典
    """
    articles = []

    for source in sources:
        # 检查是否启用
        if not source.get("enabled", True):
            continue

        try:
            source_id = source.get("id", "unknown")
            source_name = source.get("name", source_id)
            channels = source.get("channels", [])
            priority = source.get("priority", False)
            topics = source.get("topics", [])

            if not channels:
                logger.warning(f"Source {source_id} has no channels, skipping")
                continue

            for channel in channels:
                # 构建频道 URL
                if channel.startswith("http"):
                    channel_url = channel
                else:
                    # 假设是频道 ID
                    channel_url = f"https://www.youtube.com/channel/{channel}"

                logger.info(f"Fetching {source_name}: {channel}...")

                # 获取视频列表
                videos = run_ytdlp(channel_url, hours)

                for video in videos:
                    # 构建视频 URL
                    video_id = video.get("id", "")
                    video_url = video.get("url") or f"https://www.youtube.com/watch?v={video_id}"

                    article = {
                        "id": video_id,
                        "title": video.get("title", "Untitled"),
                        "url": video_url,
                        "summary": video.get("description", "")[:500] if video.get("description") else "",
                        "source": source_name,
                        "source_id": source_id,
                        "source_type": "youtube",
                        "priority": priority,
                        "topics": topics,
                        "channel": video.get("channel") or video.get("uploader", ""),
                        "duration": video.get("duration"),
                        "view_count": video.get("view_count"),
                        "published_at": None,  # flat-playlist 不提供精确时间
                    }
                    articles.append(article)

        except Exception as e:
            logger.error(f"Error fetching {source.get('id', 'unknown')}: {e}")

    return {
        "articles": articles,
        "total": len(articles),
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch YouTube videos")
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

    # 过滤 YouTube 源
    youtube_sources = [s for s in config.get("sources", []) if s.get("type") == "youtube"]

    # 抓取
    result = fetch_youtube(youtube_sources, args.hours)

    # 输出
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {result['total']} videos to {args.output}")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))

    logger.info(f"Total: {result['total']} videos")


if __name__ == "__main__":
    main()
