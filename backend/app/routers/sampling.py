"""指标取样凭据路由：凭据签发/回查、误分筛选定位、人工更正、重算与重新对比。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.services import sampling

router = APIRouter(prefix="/api/sampling", tags=["指标取样凭据"])


class CorrectPayload(BaseModel):
    review_id: int = Field(alias="复核记录id")
    new_category: str = Field(alias="人工类别")

    model_config = {"populate_by_name": True}


class RecalculatePayload(BaseModel):
    remark: str = ""


@router.get("/credentials")
def credentials() -> dict[str, Any]:
    """全部取样凭据（只追加），用于报告列表与新旧报告对照。"""
    items = sampling.list_credentials()
    return {"items": items, "total": len(items)}


@router.post("/credentials")
def issue_credential(payload: RecalculatePayload) -> dict[str, Any]:
    """对当下数据签发一张新凭据（不影响任何旧凭据）。"""
    return sampling.issue_credential(source="手动取样", remark=payload.remark)


@router.get("/credentials/{code}")
def credential_detail(code: str) -> dict[str, Any]:
    """回查一张凭据的完整快照：原数字与每一行的纳入理由都在其中。"""
    credential = sampling.get_credential(code)
    if credential is None:
        raise HTTPException(status_code=404, detail=f"取样凭据 {code} 不存在")
    return credential


@router.get("/credentials/{code}/evidence")
def credential_evidence(
    code: str,
    case_code: str | None = Query(default=None, description="按案例编号筛选/定位"),
    all_rows: bool = Query(default=False, description="false 时只返回误分明细"),
) -> dict[str, Any]:
    """凭指标取样凭据查询符合原报告判定的样本，支持案例筛选和定位。"""
    try:
        return sampling.get_credential_evidence(
            code, case_code=case_code, misclassified_only=not all_rows
        )
    except KeyError:
        raise HTTPException(status_code=404, detail=f"取样凭据 {code} 不存在")


@router.get("/misclassifications")
def misclassifications(
    case_code: str | None = Query(default=None, description="按案例编号筛选"),
    focus_case: str | None = Query(default=None, description="需要定位高亮的案例"),
) -> dict[str, Any]:
    """当下数据的后端误分列表，支持案例筛选和定位，未配对记录不会混入。"""
    return sampling.current_misclassifications(case_code=case_code, focus_case=focus_case)


@router.post("/reviews/correct")
def correct_review(payload: CorrectPayload) -> dict[str, Any]:
    """点开明细期间更正一条人工类别；只改当前数据，旧凭据保持原样。"""
    entry, message = sampling.correct_review(payload.review_id, payload.new_category)
    return {"ok": entry is not None, "message": message, "entry": entry}


@router.post("/recalculate")
def recalculate(payload: RecalculatePayload) -> dict[str, Any]:
    """更正后重算：签发新凭据并回写性能指标当前值，旧报告查证入口保留。"""
    return sampling.recalculate(payload.remark)


@router.get("/recompare/{case_code}")
def recompare(case_code: str) -> dict[str, Any]:
    """从一行详情页重新发起当下的模型对比，并附该案例在各历史凭据里的判定。"""
    result = sampling.recompare_case(case_code)
    if result["当前比较行"] is None:
        raise HTTPException(status_code=404, detail=f"案例 {case_code} 不在比较数据中")
    return result
