"""报告质量裁判：从目标覆盖、证据忠实、结构条理三个维度评分。"""

import json

from app.core.logging import get_logger
from app.services.llm_service import call_llm, parse_json_response

logger = get_logger(__name__)

_JUDGE_SYS = (
    "你是严格的 AI 应用评测专家。请根据任务目标和工作流产出的报告进行评分，"
    "只依据报告中实际呈现的内容，不要臆测。"
)

_JUDGE_TMPL = """请对以下报告打分，输出 JSON 对象（不要输出多余文字）：
{{
  "coverage": 0到100的整数,
  "faithfulness": 0到100的整数,
  "structure": 0到100的整数,
  "overall": 0到100的整数,
  "issues": ["存在的主要问题，可多条"]
}}
评分标准：
- coverage：报告是否完整覆盖任务目标要求的各个方面；
- faithfulness：结论是否有依据、是否存在无支撑的编造（报告中明确标注为补充的内容可酌情）；
- structure：结构是否清晰、逻辑是否连贯、是否便于阅读；
- overall：综合质量。

任务目标：
{goal}

报告：
{report}
"""


def judge_report(goal: str, report: str) -> dict:
    prompt = _JUDGE_TMPL.format(goal=goal, report=report[:6000])
    messages = [
        {"role": "system", "content": _JUDGE_SYS},
        {"role": "user", "content": prompt},
    ]
    resp = call_llm(messages, temperature=0.0)
    data = parse_json_response(resp)
    for key in ("coverage", "faithfulness", "structure", "overall"):
        data[key] = float(data.get(key, 0))
    data.setdefault("issues", [])
    return data
