"""指标取样凭据领域服务。

职责：
- 把预测结果（左侧）与人工复核（右侧）按案例编号配成比较行；
- 给出每一行的纳入/排除理由，未完成两边配对的记录留在比较数据但被指标排除；
- 签发只追加、不可变的「指标取样凭据」快照，旧报告数字与各行判定可永久回查；
- 支持更正人工类别后重算（产生新凭据，旧凭据保留）与按当下数据重新发起模型对比。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

METRIC_NAME = "物流误分笔数"
LOGISTICS = "物流"
FIRST_CREDENTIAL_CODE = "MSC-2026-1120-0001"
FIRST_CREDENTIAL_DATE = "2026-11-20T09:00:00"

# 纳入理由
REASON_PAIRED_MATCH = "已配对：模型判物流且人工确认物流，纳入指标但不计误分"
REASON_PAIRED_MISCLASS = "已配对：模型判物流而人工判定不同，计入物流误分"
REASON_PAIRED_OUT_OF_SCOPE = "已配对：模型未判物流，不在物流误分口径内，指标排除"
REASON_LEFT_ONLY = "无右侧记录：缺少人工复核，未完成两边配对，指标排除"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _review_index() -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for review in store.rows("review"):
        case_code = str(review.get("预测编号", ""))
        if case_code and case_code not in index:
            index[case_code] = review
    return index


def build_comparison_rows() -> list[dict[str, Any]]:
    """用当前的预测结果和人工复核构建比较行（左连接：无右侧记录也保留）。"""
    reviews = _review_index()
    rows: list[dict[str, Any]] = []
    for prediction in store.rows("prediction"):
        case_code = str(prediction.get("案例编号", ""))
        review = reviews.get(case_code)
        model_category = str(prediction.get("预测类别", "") or "")
        manual_category = str(review.get("最终类别", "")) if review else ""
        paired = review is not None
        # 物流误分口径：模型判了物流、且两边已完成配对的行才纳入指标；
        # 模型未判物流的配对行与无右侧记录的行都留在比较数据里但被指标排除。
        in_scope = paired and model_category == LOGISTICS
        if not paired:
            reason = REASON_LEFT_ONLY
        elif not in_scope:
            reason = REASON_PAIRED_OUT_OF_SCOPE
        elif model_category == manual_category:
            reason = REASON_PAIRED_MATCH
        else:
            reason = REASON_PAIRED_MISCLASS
        misclassified = reason == REASON_PAIRED_MISCLASS
        rows.append(
            {
                "案例编号": case_code,
                "预测编号": prediction.get("登记编号", case_code),
                "复核编号": review.get("登记编号", "") if review else "",
                "模型版本": prediction.get("模型版本", ""),
                "模型类别": model_category,
                "置信度": prediction.get("置信度", ""),
                "人工类别": manual_category,
                "复核人员": review.get("复核人员", "") if review else "",
                "已配对": paired,
                "纳入指标": in_scope,
                "误分": misclassified,
                "纳入理由": reason,
                "预测记录id": prediction.get("id"),
                "复核记录id": review.get("id") if review else None,
            }
        )
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, int]:
    paired = sum(1 for row in rows if row["已配对"])
    in_scope = sum(1 for row in rows if row["纳入指标"])
    misclassified = sum(1 for row in rows if row["误分"])
    excluded = len(rows) - in_scope
    return {
        "比较数据行数": len(rows),
        "已配对行数": paired,
        "纳入指标行数": in_scope,
        "指标排除行数": excluded,
        "物流误分笔数": misclassified,
    }


def _next_credential_code() -> str:
    existing = store.list_credentials()
    if not existing:
        return FIRST_CREDENTIAL_CODE
    seq = len(existing) + 1
    return f"MSC-{datetime.now().strftime('%Y%m%d')}-{seq:04d}"


def issue_credential(*, source: str, remark: str = "") -> dict[str, Any]:
    """对当下数据取样并签发不可变凭据；重算时同样走这里，旧凭据原样保留。"""
    rows = build_comparison_rows()
    stats = summarize(rows)
    code = _next_credential_code()
    created_at = _now()
    payload = {
        "指标名称": METRIC_NAME,
        "来源": source,
        "附注": remark,
        "统计": stats,
        "比较行": rows,
    }
    store.save_credential(code, payload, created_at)
    return store.get_credential(code)  # type: ignore[return-value]


def ensure_seed_credential() -> None:
    """首次启动时按种子数据签发旧报告凭据（数字与「物流误分笔数=7」对齐）。"""
    if store.credential_count() > 0:
        return
    rows = build_comparison_rows()
    stats = summarize(rows)
    payload = {
        "指标名称": METRIC_NAME,
        "来源": "历史报告签发",
        "附注": "旧报告留档：物流误分7笔，支持质检员按凭据回查当时人工结果",
        "统计": stats,
        "比较行": rows,
    }
    store.save_credential(FIRST_CREDENTIAL_CODE, payload, FIRST_CREDENTIAL_DATE)


def list_credentials() -> list[dict[str, Any]]:
    return store.list_credentials()


def get_credential(code: str) -> dict[str, Any] | None:
    return store.get_credential(code)


def get_credential_evidence(
    code: str, *, case_code: str | None = None, misclassified_only: bool = True
) -> dict[str, Any]:
    """按凭据查询符合原报告判定的样本，支持案例筛选与定位。

    数据完全取自凭据快照，因此重复打开旧报告看到的永远是当时的数据。
    """
    credential = store.get_credential(code)
    if credential is None:
        raise KeyError(code)
    rows = list(credential.get("比较行", []))
    if misclassified_only:
        rows = [row for row in rows if row.get("误分")]
    if case_code:
        needle = case_code.strip().casefold()
        rows = [row for row in rows if needle in str(row.get("案例编号", "")).casefold()]
    stats = dict(credential.get("统计", {}))
    stats["本次返回行数"] = len(rows)
    return {
        "凭据编号": credential["凭据编号"],
        "签发时间": credential["签发时间"],
        "指标名称": credential.get("指标名称", METRIC_NAME),
        "统计": stats,
        "比较行": rows,
    }


def correct_review(review_id: int, new_category: str) -> tuple[dict[str, Any] | None, str]:
    """更正一条人工复核的最终类别，并留下审计追踪。

    更正只改当前业务数据，历史凭据快照不受影响；随后由重算动作签发新凭据。
    """
    new_category = (new_category or "").strip()
    if not new_category:
        return None, "更正后的人工类别不能为空"
    with store.edit("review"):
        review = store.find("review", review_id)
        if review is None:
            return None, f"人工复核 {review_id} 不存在或已归档"
        old_category = str(review.get("最终类别", ""))
        if old_category == new_category:
            return review, "人工类别未变化，无需更正"
        review["最终类别"] = new_category
        review["status"] = "已确认"
        review["pending"] = False
        snapshot = dict(review)
    _append_audit(review_id, old_category, new_category)
    return snapshot, f"人工类别已由「{old_category}」更正为「{new_category}」"


def _append_audit(review_id: int, old_category: str, new_category: str) -> None:
    with store.edit("audit"):
        rows = store.rows("audit")
        entry = {
            "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
            "status": "已确认",
            "pending": False,
            "abnormal": False,
            "操作时间": _now(),
            "操作类型": "人工类别更正",
            "操作人员": "质检员甲",
            "影响范围": f"人工复核 {review_id}：{old_category} → {new_category}",
            "登记编号": f"AUDI-CORR-{review_id}",
            "负责人": "质检员甲",
            "附注": "更正后需重算物流误分指标，历史取样凭据保留不变",
        }
        rows.append(entry)


def recalculate(remark: str = "") -> dict[str, Any]:
    """按更正后的当下数据重算并签发新凭据，同时回写性能指标当前值。"""
    credential = issue_credential(source="更正后重算", remark=remark or "人工类别更正后重算")
    latest_value = str(credential["统计"]["物流误分笔数"])
    with store.edit("metric"):
        for row in store.rows("metric"):
            if row.get("指标名称") == METRIC_NAME:
                row["当前值"] = latest_value
                row["附注"] = f"指标取样凭据：{credential['凭据编号']}"
                row["status"] = "已确认"
                row["pending"] = False
    return credential


def current_misclassifications(
    *, case_code: str | None = None, focus_case: str | None = None
) -> dict[str, Any]:
    """当下模型对比：后端误分列表支持案例筛选和定位（不依赖任何历史凭据）。"""
    rows = build_comparison_rows()
    evidence = [row for row in rows if row["误分"]]
    if case_code:
        needle = case_code.strip().casefold()
        evidence = [row for row in evidence if needle in str(row.get("案例编号", "")).casefold()]
    return {
        "统计": summarize(rows),
        "比较行": evidence,
        "全部比较行": rows,
        "定位案例": focus_case or case_code or "",
    }


def recompare_case(case_code: str) -> dict[str, Any]:
    """从一行详情页重新发起当下的模型对比，核对同一案例旧报告与当前结果。"""
    case_code = case_code.strip()
    current = current_misclassifications(case_code=case_code, focus_case=case_code)
    matched = [row for row in current["全部比较行"] if str(row.get("案例编号")) == case_code]
    history: list[dict[str, Any]] = []
    for credential in store.list_credentials():
        for row in credential.get("比较行", []):
            if str(row.get("案例编号")) == case_code:
                history.append(
                    {
                        "凭据编号": credential["凭据编号"],
                        "签发时间": credential["签发时间"],
                        "模型类别": row.get("模型类别"),
                        "人工类别": row.get("人工类别"),
                        "误分": row.get("误分"),
                        "纳入指标": row.get("纳入指标"),
                        "纳入理由": row.get("纳入理由"),
                    }
                )
    return {
        "案例编号": case_code,
        "当前比较行": matched[0] if matched else None,
        "历史凭据记录": history,
        "当前误分总数": current["统计"]["物流误分笔数"],
    }
