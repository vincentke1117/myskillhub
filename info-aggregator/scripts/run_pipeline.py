#!/usr/bin/env python3
"""
Info-Aggregator 统一入口

并行抓取多源内容，合并去重评分,生成简报。

Usage:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --hours 24
    python scripts/run_pipeline.py --sources rss,twitter
    python scripts/run_pipeline.py --output ./my-digest.json
"""

import argparse
import json
import sys
import logging
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List

# 添加 scripts 目录到路径
SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR.parent))

from scripts.fetch_rss import fetch_rss
from scripts.fetch_twitter import fetch_twitter
from scripts.fetch_youtube import fetch_youtube
from scripts.fetch_github import fetch_github
from scripts.merge_sources import merge_and_score


def setup_logging(verbose: bool = False) -> logging.Logger:
    """设置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S"
    )
    return logging.getLogger(__name__)


def load_config(config_dir: Path) -> Dict:
    """加载配置"""
    config_file = config_dir / "sources.json"
    if not config_file.exists():
        config_file = Path("config/defaults/sources.json")

    with open(config_file, encoding="utf-8") as f:
        return json.load(f)


def filter_sources(config: Dict, sources: List[str], disable: List[str]) -> Dict:
    """过滤数据源"""
    filtered = []
    for source in config.get("sources", []):
        source_id = source.get("id", "")
        source_type = source.get("type", "")

        # 禁用检查
        if source_id in disable or source_type in disable:
            continue

        # 指定源检查
        if sources and source_type not in sources and source_id not in sources:
            continue

        filtered.append(source)

    return {"sources": filtered}


def run_fetch(name: str, sources: List[Dict], hours: int) -> Dict[str, Any]:
    """执行单个抓取任务"""
    try:
        if name == "rss":
            return fetch_rss(sources, hours)
        elif name == "twitter":
            return fetch_twitter(sources, hours)
        elif name == "youtube":
            return fetch_youtube(sources, hours)
        elif name == "github":
            return fetch_github(sources, hours)
        else:
            return {"articles": [], "error": f"Unknown source type: {name}"}
    except Exception as e:
        return {"articles": [], "error": str(e)}


def run_pipeline(
    config_dir: Path,
    hours: int = 48,
    sources: List[str] = None,
    disable: List[str] = None,
    output: Path = None,
    verbose: bool = False
) -> Dict[str, Any]:
    """
    运行完整 Pipeline

    1. 加载配置
    2. 并行抓取
    3. 合并去重评分
    4. 输出结果
    """
    logger = setup_logging(verbose)

    # 1. 加载配置
    config = load_config(config_dir)
    config = filter_sources(config, sources or [], disable or [])

    if verbose:
        logger.info(f"Loaded {len(config['sources'])} sources")

    # 2. 按类型分组
    source_groups = {}
    for source in config["sources"]:
        source_type = source["type"]
        if source_type not in source_groups:
            source_groups[source_type] = []
        source_groups[source_type].append(source)

    # 3. 并行抓取
    all_articles = []
    fetch_results = []

    with ThreadPoolExecutor(max_workers=len(source_groups)) as executor:
        futures = {}
        for source_type, source_list in source_groups.items():
            future = executor.submit(run_fetch, source_type, source_list, hours)
            futures[future] = source_type

        for future in as_completed(futures):
            source_type = futures[future]
            try:
                result = future.result()
                count = len(result.get("articles", []))
                all_articles.extend(result.get("articles", []))
                fetch_results.append({"type": source_type, "count": count, "status": "ok"})
                if verbose:
                    logger.info(f"  [OK] {source_type}: {count} items")
            except Exception as e:
                fetch_results.append({"type": source_type, "count": 0, "status": "error", "error": str(e)})
                if verbose:
                    logger.info(f"  [FAIL] {source_type}: {e}")

    # 4. 合并去重评分
    merged = merge_and_score({"articles": all_articles}, {})

    # 5. 输出
    result = {
        "articles": merged["articles"],
        "total": merged["total"],
        "fetch_results": fetch_results,
        "fetched_at": datetime.now().isoformat(),
        "config": {
            "hours": hours,
            "sources": sources,
            "disable": disable,
        }
    }

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved {result['total']} articles to {output}")

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Info-Aggregator: Unified information aggregation tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", type=Path, default=Path("config/defaults"), help="Config directory")
    parser.add_argument("--hours", type=int, default=48, help="Time window in hours")
    parser.add_argument("--sources", type=str, default="", help="Comma-separated source types to include")
    parser.add_argument("--disable", type=str, default="", help="Comma-separated source types to disable")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Output file path")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--force", action="store_true", help="Force refresh")

    args = parser.parse_args()

    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    disable = [s.strip() for s in args.disable.split(",") if s.strip()]

    # 默认输出路径
    if not args.output:
        args.output = Path(f"output/{datetime.now().strftime('%Y-%m-%d')}-digest.json")

    # 确保输出目录存在
    args.output.parent.mkdir(parents=True, exist_ok=True)

    result = run_pipeline(
        config_dir=args.config,
        hours=args.hours,
        sources=sources,
        disable=disable,
        output=args.output,
        verbose=args.verbose
    )

    print(f"\n[Pipeline Summary]")
    print(f"   Total articles: {result['total']}")
    for fr in result["fetch_results"]:
        status = "[OK]" if fr["status"] == "ok" else "[FAIL]"
        print(f"   {status} {fr['type']}: {fr['count']} items")
    print(f"   Output: {args.output}")


if __name__ == "__main__":
    main()
