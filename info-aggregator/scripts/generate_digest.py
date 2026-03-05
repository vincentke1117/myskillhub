#!/usr/bin/env python3
"""Markdown 简报生成器

将 JSON 输出转换为 Markdown 格式的简报。
"""

import json
import argparse
import re
import html
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from collections import defaultdict


def clean_html(text: str) -> str:
    """移除 HTML 标签并清理文本"""
    if not text:
        return ""

    try:
        # 解码 HTML 实体 (如 &amp; -> &, &nbsp; -> space)
        text = html.unescape(text)

    except Exception:
        pass

    # 移除 style 和 script 标签及其内容
    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)

    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)  # 移除 HTML 注释
    # 移除完整的 HTML 标签 (使用 DOTALL 标志匹配跨行的标签属性)
    text = re.sub(r'<[^>]+>', ' ', text, flags=re.DOTALL)
    # 移除不完整的 HTML 标签 (如 "<div style=..." 没有闭合的 >)
    text = re.sub(r'<[a-zA-Z][^>]*$', '', text)
    # 移除多余的空白字符
    text = re.sub(r'\s+', ' ', text)
    # 截断过长文本
    text = text.strip()
    return text


def truncate_text(text: str, max_length: int = 150) -> str:
    """截断文本到指定长度，先清理 HTML 再截断，然后再次清理残留标签"""
    if not text:
        return ""
    # 先清理 HTML
    text = clean_html(text)
    if len(text) <= max_length:
        return text
    # 在单词边界处截断，避免截断在单词中间
    truncated = text[:max_length].rsplit(' ', 1)[0]
    if not truncated:
        truncated = text[:max_length]
    # 再次清理可能因截断产生的不完整 HTML 标签
    truncated = re.sub(r'<[^>]*$', '', truncated)  # 移除不完整的开始标签
    truncated = re.sub(r'^[^<]*>', '', truncated)  # 移除不完整的结束标签
    truncated = re.sub(r'<[^>]*>', '', truncated)  # 移除任何残留的完整或不完整标签
    return truncated.strip()


def escape_markdown(text: str) -> str:
    """转义 Markdown 特殊字符"""
    if not text:
        return ""
    # 转义可能导致问题的字符
    text = text.replace('\\', '\\\\')
    text = text.replace('[', '\\[')
    text = text.replace(']', '\\]')
    return text


def generate_markdown(data: Dict[str, Any]) -> str:
    """
    生成 Markdown 简报

    Args:
        data: 包含 articles 的字典

    Returns:
        Markdown 格式的简报
    """
    articles = data.get("articles", [])
    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H:%M")

    lines = [
        f"# {date_str} 科技简报",
        "",
        f"> 生成时间: {date_str} {time_str}",
        f"> 总计: {len(articles)} 条",
        "",
        "---",
        "",
    ]

    # 1. 高分推荐 (Score > 70)
    high_score = sorted(
        [a for a in articles if a.get("score", 0) > 70],
        key=lambda x: x.get("score", 0),
        reverse=True
    )[:10]

    if high_score:
        lines.append("## 高分推荐 (Score > 70)")
        lines.append("")
        for article in high_score:
            title = article.get("title", "Untitled")
            url = article.get("url", "")
            source = article.get("source", "Unknown")
            score = article.get("score", 0)
            lines.append(f"- [{escape_markdown(title)}]({url}) - {source} | Score: {score:.0f}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # 2. 按来源类型分组
    by_type = defaultdict(list)
    for article in articles:
        source_type = article.get("source_type", "other")
        by_type[source_type].append(article)

    # 3. RSS 源
    if "rss" in by_type:
        lines.append("## RSS 源")
        lines.append("")

        # 按具体来源分组
        by_source = defaultdict(list)
        for a in by_type["rss"]:
            by_source[a.get("source", "Unknown")].append(a)

        # 按文章数量排序
        for source, source_articles in sorted(by_source.items(), key=lambda x: -len(x[1])):
            lines.append(f"### {source}")
            lines.append("")

            # 按分数排序
            sorted_articles = sorted(
                source_articles,
                key=lambda x: x.get("score", 0),
                reverse=True
            )

            for article in sorted_articles[:20]:
                title = article.get("title", "Untitled")
                url = article.get("url", "")
                score = article.get("score", 0)
                summary = article.get("summary", "")

                lines.append(f"- [{escape_markdown(title)}]({url}) | Score: {score:.0f}")

                if summary:
                    summary_text = truncate_text(summary, 150)
                    if summary_text:
                        # 确保没有残留的 HTML 标签
                        summary_text = re.sub(r'<[^>]*>', '', summary_text).strip()
                        if summary_text:
                            lines.append(f"  > {summary_text}...")

            lines.append("")

    # 4. Twitter
    if "twitter" in by_type:
        lines.append("## Twitter")
        lines.append("")

        # 按作者分组
        by_author = defaultdict(list)
        for a in by_type["twitter"]:
            author = a.get("author", a.get("source", "Unknown"))
            by_author[author].append(a)

        for author, author_articles in sorted(by_author.items()):
            lines.append(f"### {author}")
            lines.append("")

            sorted_articles = sorted(
                author_articles,
                key=lambda x: x.get("score", 0),
                reverse=True
            )

            for article in sorted_articles[:20]:
                title = article.get("title", "Untitled")
                url = article.get("url", "")
                score = article.get("score", 0)
                title_short = truncate_text(title, 80)
                lines.append(f"- [{escape_markdown(title_short)}]({url}) | Score: {score:.0f}")

            lines.append("")

    # 5. YouTube
    if "youtube" in by_type:
        lines.append("## YouTube")
        lines.append("")

        # 按频道分组
        by_channel = defaultdict(list)
        for a in by_type["youtube"]:
            channel = a.get("source", "Unknown")
            by_channel[channel].append(a)

        for channel, channel_articles in sorted(by_channel.items()):
            lines.append(f"### {channel}")
            lines.append("")

            sorted_articles = sorted(
                channel_articles,
                key=lambda x: x.get("score", 0),
                reverse=True
            )

            for article in sorted_articles[:20]:
                title = article.get("title", "Untitled")
                url = article.get("url", "")
                score = article.get("score", 0)
                description = article.get("summary", "")

                lines.append(f"- [{escape_markdown(title)}]({url}) | Score: {score:.0f}")

                if description:
                    desc_text = truncate_text(description, 150)
                    if desc_text:
                        lines.append(f"  > {desc_text}...")

            lines.append("")

    # 6. GitHub
    github_articles = by_type.get("github", []) + by_type.get("github-trending", [])
    if github_articles:
        lines.append("## GitHub Releases")
        lines.append("")

        # 按仓库分组
        by_repo = defaultdict(list)
        for a in github_articles:
            repo = a.get("repo", a.get("source", "Unknown"))
            by_repo[repo].append(a)

        for repo, repo_articles in sorted(by_repo.items()):
            lines.append(f"### {repo}")
            lines.append("")

            sorted_articles = sorted(
                repo_articles,
                key=lambda x: x.get("score", 0),
                reverse=True
            )

            for article in sorted_articles[:20]:
                title = article.get("title", "Untitled")
                url = article.get("url", "")
                score = article.get("score", 0)
                notes = article.get("summary", "")

                lines.append(f"- [{escape_markdown(title)}]({url}) | Score: {score:.0f}")

                if notes:
                    notes_text = truncate_text(notes, 150)
                    if notes_text:
                        lines.append(f"  > {notes_text}...")

            lines.append("")

    # 7. 统计
    lines.append("---")
    lines.append("")
    lines.append("## 统计")
    lines.append("")
    lines.append("| 来源 | 数量 | 平均分 |")
    lines.append("|------|------|--------|")

    by_source = defaultdict(list)
    for a in articles:
        by_source[a.get("source", "Unknown")].append(a)

    for source, source_articles in sorted(by_source.items(), key=lambda x: -len(x[1])):
        count = len(source_articles)
        avg_score = sum(a.get("score", 0) for a in source_articles) / count if count > 0 else 0
        lines.append(f"| {source} | {count} | {avg_score:.1f} |")

    lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Generate Markdown digest")
    parser.add_argument(
        "--input", "-i",
        type=Path,
        required=True,
        help="Input JSON file"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=None,
        help="Output Markdown file (default: stdout)"
    )

    args = parser.parse_args()

    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}")
        return 1

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    markdown = generate_markdown(data)

    if args.output:
        # 确保输出目录存在
        args.output.parent.mkdir(parents=True, exist_ok=True)

        with open(args.output, "w", encoding="utf-8") as f:
            f.write(markdown)
        print(f"Generated: {args.output}")
    else:
        print(markdown)

    return 0


if __name__ == "__main__":
    exit(main())
