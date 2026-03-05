"""合并去重评分测试"""
import pytest
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from merge_sources import calculate_score, deduplicate, merge_and_score


def test_calculate_score_priority():
    """测试优先级加分"""
    article = {"priority": True, "title": "Test", "topics": ["ai"]}
    score = calculate_score(article, {})
    assert score >= 30  # 优先级至少 30 分


def test_calculate_score_non_priority():
    """测试非优先级基础分"""
    article = {"priority": False, "title": "Test", "topics": []}
    score = calculate_score(article, {})
    assert score >= 15  # 非优先级 15 分


def test_calculate_score_topic_bonus():
    """测试主题加分"""
    article = {"priority": True, "title": "Test", "topics": ["ai", "llm"]}
    score = calculate_score(article, {})
    assert score > 30  # 应该有主题加分


def test_calculate_score_history_penalty():
    """测试历史惩罚"""
    article = {"priority": True, "title": "Test", "url": "https://example.com/test"}
    history = {"urls": {"https://example.com/test": True}}
    score = calculate_score(article, history)
    assert score < 30  # 应该被惩罚


def test_deduplicate_by_url():
    """测试 URL 去重"""
    articles = [
        {"id": "1", "url": "https://example.com/1", "title": "Test A", "score": 80},
        {"id": "2", "url": "https://example.com/1", "title": "Test A Duplicate", "score": 70},
    ]
    result = deduplicate(articles)
    assert len(result) == 1
    assert result[0]["id"] == "1"  # 保留高分的


def test_deduplicate_by_title():
    """测试标题相似度去重"""
    articles = [
        {"id": "1", "url": "https://example.com/1", "title": "This is a test article about AI", "score": 80},
        {"id": "2", "url": "https://example.com/2", "title": "This is a test article about AI", "score": 70},
    ]
    result = deduplicate(articles)
    assert len(result) == 1


def test_deduplicate_different_titles():
    """测试不同标题不去重"""
    articles = [
        {"id": "1", "url": "https://example.com/1", "title": "AI is changing the world", "score": 80},
        {"id": "2", "url": "https://example.com/2", "title": "Machine learning basics", "score": 70},
    ]
    result = deduplicate(articles)
    assert len(result) == 2


def test_merge_and_score_structure():
    """测试合并结果结构"""
    data = {
        "articles": [
            {"id": "1", "url": "https://example.com/1", "title": "Test", "priority": True, "topics": []}
        ]
    }
    result = merge_and_score(data, {})

    assert "articles" in result
    assert "total" in result
    assert "merged_at" in result


def test_merge_and_score_sorting():
    """测试按评分排序"""
    data = {
        "articles": [
            {"id": "1", "url": "https://example.com/1", "title": "Low", "priority": False, "topics": [], "score": 50},
            {"id": "2", "url": "https://example.com/2", "title": "High", "priority": True, "topics": ["ai"], "score": 80},
        ]
    }
    result = merge_and_score(data, {})

    # 应该按评分降序排列
    assert result["articles"][0]["id"] == "2"
