"""模型 JSON 返回解析测试。"""

import pytest

from app.core.exceptions import LLMServiceError
from app.services.llm_service import parse_json_response


def test_raw_json():
    assert parse_json_response('{"a": 1, "b": "x"}') == {"a": 1, "b": "x"}


def test_fenced_json():
    text = '```json\n{"score": 88, "pass": true}\n```'
    data = parse_json_response(text)
    assert data["score"] == 88
    assert data["pass"] is True


def test_json_with_surrounding_text():
    text = '好的，结果如下：\n{"category": "概述"}\n以上。'
    assert parse_json_response(text)["category"] == "概述"


def test_invalid_json_raises():
    with pytest.raises(LLMServiceError):
        parse_json_response("没有任何JSON内容")
