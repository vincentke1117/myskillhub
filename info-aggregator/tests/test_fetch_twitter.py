"""Twitter 抓取器测试"""
import pytest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from fetch_twitter import fetch_twitter, run_xreach


def test_run_xreach_success():
    """测试 xreach 命令成功执行"""
    with patch('fetch_twitter.subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='[{"text": "test tweet", "url": "https://x.com/1"}]'
        )
        result = run_xreach("from:test")
        assert "tweets" in result or isinstance(result, list)


def test_fetch_twitter_structure():
    """测试返回结构"""
    with patch('fetch_twitter.run_xreach') as mock_xreach:
        mock_xreach.return_value = {"tweets": [{"text": "test", "url": "http://x.com/1"}]}
        sources = [{"id": "test", "accounts": ["@test"], "name": "Test", "enabled": True}]
        result = fetch_twitter(sources, hours=24)

        assert "articles" in result
        assert "total" in result
        assert "fetched_at" in result


def test_fetch_twitter_disabled_source():
    """测试禁用的源不会被抓取"""
    sources = [{"id": "disabled", "accounts": ["@test"], "name": "Disabled", "enabled": False}]
    result = fetch_twitter(sources, hours=24)

    assert result["total"] == 0


def test_fetch_twitter_empty_accounts():
    """测试空账号列表"""
    sources = [{"id": "empty", "accounts": [], "name": "Empty", "enabled": True}]
    result = fetch_twitter(sources, hours=24)

    assert result["total"] == 0
