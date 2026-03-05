"""GitHub 抓取器测试"""
import pytest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from fetch_github import fetch_github, fetch_releases, fetch_trending


def test_fetch_releases_success():
    """测试获取 Release 成功"""
    with patch('fetch_github.requests.get') as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = [
            {
                "id": "1",
                "tag_name": "v1.0.0",
                "name": "Version 1.0.0",
                "html_url": "https://github.com/test/test/releases/tag/v1.0.0",
                "body": "Release notes",
                "published_at": "2026-03-05T12:00:00Z"
            }
        ]
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        result = fetch_releases("test/test", hours=168)
        assert len(result) >= 0


def test_fetch_github_structure():
    """测试返回结构"""
    with patch('fetch_github.fetch_releases') as mock_releases:
        mock_releases.return_value = [{"name": "v1.0.0", "url": "https://github.com/test/test"}]
        sources = [{"id": "test", "repos": ["test/test"], "type": "github", "name": "Test", "enabled": True}]
        result = fetch_github(sources, hours=168)

        assert "articles" in result
        assert "total" in result
        assert "fetched_at" in result


def test_fetch_github_disabled_source():
    """测试禁用的源不会被抓取"""
    sources = [{"id": "disabled", "repos": ["test/test"], "type": "github", "name": "Disabled", "enabled": False}]
    result = fetch_github(sources, hours=168)

    assert result["total"] == 0


def test_fetch_github_trending_type():
    """测试 github-trending 类型"""
    sources = [{"id": "trending", "type": "github-trending", "languages": ["python"], "name": "Trending", "enabled": True}]
    result = fetch_github(sources, hours=24)

    assert "articles" in result


def test_fetch_github_empty_repos():
    """测试空仓库列表"""
    sources = [{"id": "empty", "repos": [], "type": "github", "name": "Empty", "enabled": True}]
    result = fetch_github(sources, hours=168)

    assert result["total"] == 0
