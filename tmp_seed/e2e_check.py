"""端到端核对：按需求故事逐句验证指标取样凭据能力（经 vite 代理同源访问）。"""
from __future__ import annotations

import json
import urllib.request

BASE = "http://127.0.0.1:5174/api/sampling"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


def check(name: str, condition: bool, detail: str = "") -> None:
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    if not condition:
        raise SystemExit(f"断言失败：{name}")


# 1. 旧报告：7 笔物流误分，可直接点数字核对
status, data = call("GET", "/credentials")
check("凭据列表可打开", status == 200 and data["total"] >= 1)
old = data["items"][0]
old_code = old["凭据编号"]
check("旧报告数字为 7 笔物流误分", old["统计"]["物流误分笔数"] == 7, str(old["统计"]))

status, ev = call("GET", f"/credentials/{old_code}/evidence")
seven = [r["案例编号"] for r in ev["比较行"]]
check("点开数字核对到 7 行且每行都属于这 7 笔", status == 200 and len(ev["比较行"]) == 7)
check("7 行全部标记误分且已配对", all(r["误分"] and r["已配对"] for r in ev["比较行"]), str(seven))

# 2. 同一张凭据能核对原数字及各行纳入理由（全量行）
status, full_ev = call("GET", f"/credentials/{old_code}/evidence?all_rows=true")
check("全量比较行含 13 行", len(full_ev["比较行"]) == 13)
check("每行都有纳入理由", all(r["纳入理由"] for r in full_ev["比较行"]))
check("原数字（7）与误分行数一致",
      sum(1 for r in full_ev["比较行"] if r["误分"]) == full_ev["统计"]["物流误分笔数"] == 7)

# 3. 无右侧记录留在比较数据但被指标排除
left_only = [r for r in full_ev["比较行"] if not r["已配对"]]
check("无右侧记录保留在比较数据", len(left_only) == 4, str([r["案例编号"] for r in left_only]))
check("无右侧记录全部被指标排除", all(not r["纳入指标"] for r in left_only))
check("排除理由明确", all("未完成两边配对" in r["纳入理由"] for r in left_only))

# 4. 未完成两边配对的记录不能混进误分明细
check("误分明细中没有未配对记录",
      all(r["已配对"] for r in ev["比较行"]) and "CASE-1010" not in seven)

# 5. 后端误分列表支持案例筛选和定位
status, loc = call("GET", "/misclassifications?case_code=CASE-1002&focus_case=CASE-1002")
check("误分列表案例筛选", [r["案例编号"] for r in loc["比较行"]] == ["CASE-1002"])
check("定位案例回传", loc["定位案例"] == "CASE-1002")

# 6. 明细打开期间更正一条人工类别（CASE-1004 非物流->物流）
target = next(r for r in full_ev["比较行"] if r["案例编号"] == "CASE-1004")
review_id = target["复核记录id"]
check("更正前该行在 7 笔内且人工为非物流", target["误分"] and target["人工类别"] == "非物流")
status, corr = call("POST", "/reviews/correct", {"复核记录id": review_id, "人工类别": "物流"})
check("更正成功", status == 200 and corr["ok"], corr.get("message", ""))

# 7. 更正后立刻重开旧报告：原数据必须保留
status, old_again = call("GET", f"/credentials/{old_code}/evidence")
check("旧报告仍是 7 笔", len(old_again["比较行"]) == 7)
old_1004 = next(r for r in old_again["比较行"] if r["案例编号"] == "CASE-1004")
check("旧报告里 CASE-1004 人工结果保持非物流、仍误分",
      old_1004["人工类别"] == "非物流" and old_1004["误分"])

# 8. 重算已经变化的历史误分结果，保留旧报告查证入口
status, new_cred = call("POST", "/recalculate", {"remark": "专员更正一案后重算"})
new_code = new_cred["凭据编号"]
check("重算产生新凭据且编号不同于旧凭据", new_code != old_code)
check("新报告误分变为 6 笔", new_cred["统计"]["物流误分笔数"] == 6)
status, new_ev = call("GET", f"/credentials/{new_code}/evidence")
new_cases = [r["案例编号"] for r in new_ev["比较行"]]
check("新报告 6 行且被更正行已移出", len(new_cases) == 6 and "CASE-1004" not in new_cases)
status, creds = call("GET", "/credentials")
check("旧报告查证入口保留", any(c["凭据编号"] == old_code for c in creds["items"]))
check("凭据只追加（共 2 张）", creds["total"] == 2)

# 9. 数字、明细、纳入理由不能一新一旧（新凭据内部自洽）
new_full = next(c for c in creds["items"] if c["凭据编号"] == new_code)
check("新凭据数字与明细同源", new_full["统计"]["物流误分笔数"] == len(new_ev["比较行"]) == 6)
check("新凭据每行理由与误分标记一致",
      all(("计入物流误分" in r["纳入理由"]) == r["误分"]
          for r in call("GET", f"/credentials/{new_code}/evidence?all_rows=true")[1]["比较行"]))

# 10. 性能指标当前值已回写为 6
with urllib.request.urlopen("http://127.0.0.1:5174/api/metric") as resp:
    metrics = json.loads(resp.read().decode())["items"]
metric_row = next(m for m in metrics if m["指标名称"] == "物流误分笔数")
check("性能指标当前值更新为 6 且指向新凭据",
      metric_row["当前值"] == "6" and new_code in metric_row["附注"], metric_row["附注"])

# 11. 从一行详情页重新发起当下模型对比：核对旧 7 笔与更正后结果
status, rc = call("GET", "/recompare/CASE-1004")
check("重新对比接口可用", status == 200)
check("当下 CASE-1004 已非误分，当下总数 6",
      rc["当前比较行"]["误分"] is False and rc["当前误分总数"] == 6)
history = {(h["凭据编号"]): h for h in rc["历史凭据记录"]}
check("历史含旧报告判定（非物流/误分）",
      history[old_code]["人工类别"] == "非物流" and history[old_code]["误分"] is True)
check("历史含新报告判定（物流/非误分）",
      history[new_code]["人工类别"] == "物流" and history[new_code]["误分"] is False)

# 12. 对比视图凭凭据查询符合原报告判定的样本（凭据证据接口）
status, scoped = call("GET", f"/credentials/{old_code}/evidence?case_code=CASE-1001")
check("凭凭据按案例定位原报告样本",
      status == 200 and [r["案例编号"] for r in scoped["比较行"]] == ["CASE-1001"]
      and scoped["比较行"][0]["误分"] is True)

# 13. 审计追踪记录了更正
with urllib.request.urlopen("http://127.0.0.1:5174/api/audit") as resp:
    audits = json.loads(resp.read().decode())["items"]
check("审计追踪含人工类别更正", any(a["操作类型"] == "人工类别更正" for a in audits))

# 14. SPA 路由可打开取样凭据页
with urllib.request.urlopen("http://127.0.0.1:5174/sampling") as resp:
    html = resp.read().decode()
check("前端 /sampling 路由由 SPA 承载", resp.status == 200 and "<div id=\"app\"></div>" in html)

print("\n全部断言通过。")
