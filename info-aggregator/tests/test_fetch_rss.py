"""RSS 抓取器测试"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

# 添加 scripts 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from fetch_rss import fetch_rss, parse_date


def test_parse_date():
    """测试日期解析"""
    # 测试带时区的时间
    from datetime import timezone
    utc_time = datetime(2026, 3, 5, 12, 0, 0, tzinfo=timezone.utc)
    result = parse_date(utc_time)
    assert result is not None

    # 测试 None
    assert parse_date(None) is None


def test_fetch_rss_basic():
    """测试基本 RSS 抓取结构"""
    sources = [
        {"id": "test", "url": "https://hnrss.org/frontpage", "name": "Test", "enabled": True}
    ]
    result = fetch_rss(sources, hours=48)

    assert "articles" in result
    assert "total" in result
    assert "fetched_at" in result


def test_fetch_rss_disabled_source():
    """测试禁用的源不会被抓取"""
    sources = [
        {"id": "disabled", "url": "https://example.com/feed", "name": "Disabled", "enabled": False}
    ]
    result = fetch_rss(sources, hours=48)

    assert result["total"] == 0


def test_fetch_rss_empty_sources():
    """测试空源列表"""
    result = fetch_rss([], hours=48)

    assert result["total"] == 0
    assert result["articles"] == []
