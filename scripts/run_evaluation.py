"""多 Agent 平台批量评测：对一组基准目标运行工作流并用裁判模型评分。

用法（在 backend 目录）：
  .venv\\Scripts\\python.exe ..\\scripts\\run_evaluation.py
输出：
  docs/evaluation_report.json
  docs/evaluation_report.html
"""

import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

# 让脚本能导入 app
BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.evaluation.judge import judge_report  # noqa: E402

BASE = "http://127.0.0.1:8000"
DOCS = Path(__file__).resolve().parents[1] / "docs"

GOALS = [
    "基于企业知识库，调研混合检索与重排序的主流方案，对比优缺点，生成一份技术调研报告。",
    "不依赖知识库，对比 RAG 与微调（Fine-tuning）各自的适用场景，生成一份决策建议报告。",
    "基于企业知识库，说明 RRF 融合为什么免调参，以及它的适用前提与局限。",
    "调研多 Agent 系统中常见的协作模式（层级式、对等式、群体验商等），分析优劣并给出选型建议。",
    "基于企业知识库，给出一个 RAG 检索链路（召回→融合→重排）的工程落地步骤与评估指标。",
]


def run_one(client: httpx.Client, goal: str) -> dict:
    tid = client.post("/api/tasks", json={"goal": goal}).json()["data"]["task_id"]
    started = time.time()
    while True:
        t = client.get(f"/api/tasks/{tid}").json()["data"]
        if t["status"] in ("succeeded", "failed"):
            break
        time.sleep(4)
    t["duration_sec"] = round(time.time() - started, 1)

    # 从步骤里提取工具调用信息
    tool_steps = [s for s in t.get("steps", []) if "使用工具" in s.get("detail", "")]
    t["tools_used"] = tool_steps[0]["detail"] if tool_steps else ""

    if t["status"] == "succeeded" and t["final_report"]:
        t["judge"] = judge_report(goal, t["final_report"])
    else:
        t["judge"] = None
    return t


def avg(values):
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 2) if values else None


def build_html(summary: dict, cases: list[dict]) -> str:
    rows = []
    for i, c in enumerate(cases, 1):
        j = c.get("judge") or {}
        rows.append(
            f"<tr><td>{i}</td><td class='g'>{c['goal']}</td>"
            f"<td><span class='b {c['status']}'>{c['status']}</span></td>"
            f"<td>{c.get('review_score') if c.get('review_score') is not None else '-'}</td>"
            f"<td>{j.get('coverage','-')}</td><td>{j.get('faithfulness','-')}</td>"
            f"<td>{j.get('structure','-')}</td><td>{j.get('overall','-')}</td>"
            f"<td>{c['duration_sec']}s</td><td>{len(c['final_report'])}</td></tr>"
        )
    issues = []
    for c in cases:
        if c.get("judge") and c["judge"].get("issues"):
            for it in c["judge"]["issues"]:
                issues.append(f"<li><b>{c['goal'][:24]}…</b>：{it}</li>")
    return f"""<html><head><meta charset="utf-8"><title>多Agent平台评测报告</title>
<style>
body{{font-family:"Microsoft YaHei",sans-serif;background:#f4f7fa;color:#2c3e50;margin:0;padding:30px;}}
h1{{color:#1a5276;}} .sub{{color:#7f8c8d;font-size:13px;margin-bottom:20px;}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:24px;}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 20px;min-width:130px;}}
.card .v{{font-size:24px;font-weight:bold;color:#2874a6;}} .card .k{{font-size:12px;color:#7f8c8d;margin-top:4px;}}
table{{border-collapse:collapse;width:100%;background:#fff;border-radius:10px;overflow:hidden;font-size:12.5px;}}
th,td{{padding:9px 10px;border-bottom:1px solid #f0f4f8;text-align:left;}}
th{{background:#1f6391;color:#fff;font-weight:normal;}} td.g{{max-width:280px;}}
.b{{padding:2px 9px;border-radius:10px;font-size:11px;}}
.b.succeeded{{background:#e9f7ef;color:#1e8449;}} .b.failed{{background:#fdedec;color:#c0392b;}}
h2{{font-size:16px;color:#1a5276;margin-top:28px;}} li{{font-size:13px;margin:6px 0;line-height:1.6;}}
</style></head><body>
<h1>多 Agent 协作平台 · 评测报告</h1>
<div class="sub">生成时间：{summary['generated_at']} · 基准用例：{summary['total']} 个 · 评测维度：成功率 / 审校分 / 裁判三维分 / 耗时 / 篇幅</div>
<div class="cards">
<div class="card"><div class="v">{summary['success_rate']}%</div><div class="k">成功率</div></div>
<div class="card"><div class="v">{summary['avg_review_score']}</div><div class="k">平均审校分</div></div>
<div class="card"><div class="v">{summary['avg_judge_overall']}</div><div class="k">裁判综合分</div></div>
<div class="card"><div class="v">{summary['avg_faithfulness']}</div><div class="k">证据忠实</div></div>
<div class="card"><div class="v">{summary['avg_coverage']}</div><div class="k">目标覆盖</div></div>
<div class="card"><div class="v">{summary['avg_duration_sec']}s</div><div class="k">平均耗时</div></div>
</div>
<table><thead><tr><th>#</th><th>目标</th><th>状态</th><th>审校</th><th>覆盖</th><th>忠实</th><th>结构</th><th>综合</th><th>耗时</th><th>字数</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>裁判指出的主要问题</h2><ul>{''.join(issues) or '<li>无明显问题</li>'}</ul>
</body></html>"""


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    cases = []
    with httpx.Client(base_url=BASE, timeout=120) as client:
        for i, goal in enumerate(GOALS, 1):
            print(f"[{i}/{len(GOALS)}] {goal[:30]}…", flush=True)
            cases.append(run_one(client, goal))

    succeeded = [c for c in cases if c["status"] == "succeeded"]
    judged = [c["judge"] for c in succeeded if c.get("judge")]
    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total": len(cases),
        "succeeded": len(succeeded),
        "success_rate": round(100 * len(succeeded) / len(cases), 1),
        "avg_review_score": avg([c.get("review_score") for c in succeeded]),
        "avg_judge_overall": avg([j["overall"] for j in judged]),
        "avg_coverage": avg([j["coverage"] for j in judged]),
        "avg_faithfulness": avg([j["faithfulness"] for j in judged]),
        "avg_structure": avg([j["structure"] for j in judged]),
        "avg_duration_sec": avg([c["duration_sec"] for c in cases]),
        "avg_report_length": avg([len(c["final_report"]) for c in succeeded]),
    }

    (DOCS / "evaluation_report.json").write_text(
        json.dumps({"summary": summary, "cases": cases}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (DOCS / "evaluation_report.html").write_text(
        build_html(summary, cases), encoding="utf-8"
    )
    print("\n", json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
