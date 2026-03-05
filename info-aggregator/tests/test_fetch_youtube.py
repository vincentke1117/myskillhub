"""YouTube 抓取器测试"""
import pytest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from fetch_youtube import fetch_youtube, run_ytdlp


def test_run_ytdlp_success():
    """测试 yt-dlp 命令成功执行"""
    with patch('fetch_youtube.subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='{"id": "test123", "title": "Test Video", "channel": "Test Channel"}'
        )
        result = run_ytdlp("https://youtube.com/channel/test", hours=48)
        assert isinstance(result, list)


def test_fetch_youtube_structure():
    """测试返回结构"""
    with patch('fetch_youtube.run_ytdlp') as mock_ytdlp:
        mock_ytdlp.return_value = [{"id": "test", "title": "Test Video"}]
        sources = [{"id": "test", "channels": ["test_channel"], "name": "Test", "enabled": True}]
        result = fetch_youtube(sources, hours=48)

        assert "articles" in result
        assert "total" in result
        assert "fetched_at" in result


def test_fetch_youtube_disabled_source():
    """测试禁用的源不会被抓取"""
    sources = [{"id": "disabled", "channels": ["test"], "name": "Disabled", "enabled": False}]
    result = fetch_youtube(sources, hours=48)

    assert result["total"] == 0


def test_fetch_youtube_empty_channels():
    """测试空频道列表"""
    sources = [{"id": "empty", "channels": [], "name": "Empty", "enabled": True}]
    result = fetch_youtube(sources, hours=48)

    assert result["total"] == 0


def test_run_ytdlp_failure():
    """测试 yt-dlp 命令执行失败"""
    with patch('fetch_youtube.subprocess.run') as mock_run:
        mock_run.side_effect = Exception("Command failed")
        result = run_ytdlp("https://youtube.com/channel/test", hours=48)
        assert result == []


def test_run_ytdlp_parse_json():
    """测试 JSON 解析"""
    with patch('fetch_youtube.subprocess.run') as mock_run:
        # 模拟多行 JSON 输出
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='{"id": "video1", "title": "Video 1"}\n{"id": "video2", "title": "Video 2"}'
        )
        result = run_ytdlp("https://youtube.com/channel/test", hours=48)
        assert len(result) == 2
        assert result[0]["id"] == "video1"
        assert result[1]["id"] == "video2"


def test_fetch_youtube_video_transformation():
    """测试视频数据转换为文章格式"""
    with patch('fetch_youtube.run_ytdlp') as mock_ytdlp:
        mock_ytdlp.return_value = [
            {
                "id": "abc123",
                "title": "Test YouTube Video",
                "channel": "Test Channel",
                "description": "This is a test video description",
                "url": "https://youtube.com/watch?v=abc123"
            }
        ]
        sources = [{
            "id": "test_source",
            "channels": ["test_channel"],
            "name": "Test Source",
            "enabled": True,
            "priority": True,
            "topics": ["ai", "ml"]
        }]
        result = fetch_youtube(sources, hours=48)

        assert result["total"] == 1
        article = result["articles"][0]
        assert article["id"] == "abc123"
        assert article["title"] == "Test YouTube Video"
        assert article["source_type"] == "youtube"
        assert article["source_id"] == "test_source"
        assert article["priority"] == True
        assert "ai" in article["topics"]


def test_fetch_youtube_empty_sources():
    """测试空源列表"""
    result = fetch_youtube([], hours=48)

    assert result["total"] == 0
    assert result["articles"] == []
