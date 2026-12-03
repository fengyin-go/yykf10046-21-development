/**
 * 指标取样凭据接口封装。
 * 凭据是只追加的不可变快照：旧报告回查永远读到签发当时的模型结果与人工判定。
 */
import { request } from './client'

export type ComparisonRow = {
  案例编号: string
  预测编号: string
  复核编号: string
  模型版本: string
  模型类别: string
  置信度: number | string
  人工类别: string
  复核人员: string
  已配对: boolean
  纳入指标: boolean
  误分: boolean
  纳入理由: string
  预测记录id: number | null
  复核记录id: number | null
}

export type CredentialStats = {
  比较数据行数: number
  已配对行数: number
  纳入指标行数: number
  指标排除行数: number
  物流误分笔数: number
  本次返回行数?: number
}

export type Credential = {
  凭据编号: string
  签发时间: string
  指标名称: string
  来源: string
  附注: string
  统计: CredentialStats
  比较行: ComparisonRow[]
}

export type Evidence = {
  凭据编号: string
  签发时间: string
  指标名称: string
  统计: CredentialStats
  比较行: ComparisonRow[]
}

export type Misclassifications = {
  统计: CredentialStats
  比较行: ComparisonRow[]
  全部比较行: ComparisonRow[]
  定位案例: string
}

export type RecompareResult = {
  案例编号: string
  当前比较行: ComparisonRow | null
  历史凭据记录: {
    凭据编号: string
    签发时间: string
    模型类别: string
    人工类别: string
    误分: boolean
    纳入指标: boolean
    纳入理由: string
  }[]
  当前误分总数: number
}

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  if (!response.ok) {
    let detail = ''
    try {
      detail = (await response.json())?.detail ?? ''
    } catch {
      detail = ''
    }
    throw new Error(detail || `接口返回 ${response.status}`)
  }
  return (await response.json()) as T
}

export async function fetchCredentials(): Promise<Credential[]> {
  const data = await readJson<{ items: Credential[]; total: number }>('/api/sampling/credentials')
  return data.items
}

export async function fetchCredential(code: string): Promise<Credential> {
  return readJson<Credential>(`/api/sampling/credentials/${encodeURIComponent(code)}`)
}

export async function fetchEvidence(
  code: string,
  options: { caseCode?: string; allRows?: boolean } = {},
): Promise<Evidence> {
  const query = new URLSearchParams()
  if (options.caseCode) query.set('case_code', options.caseCode)
  if (options.allRows) query.set('all_rows', 'true')
  const suffix = query.toString() ? `?${query}` : ''
  return readJson<Evidence>(`/api/sampling/credentials/${encodeURIComponent(code)}/evidence${suffix}`)
}

export async function fetchMisclassifications(options: {
  caseCode?: string
  focusCase?: string
} = {}): Promise<Misclassifications> {
  const query = new URLSearchParams()
  if (options.caseCode) query.set('case_code', options.caseCode)
  if (options.focusCase) query.set('focus_case', options.focusCase)
  const suffix = query.toString() ? `?${query}` : ''
  return readJson<Misclassifications>(`/api/sampling/misclassifications${suffix}`)
}

export async function correctReview(
  reviewId: number,
  newCategory: string,
): Promise<{ ok: boolean; message: string; entry: Record<string, unknown> | null }> {
  const response = await request('/api/sampling/reviews/correct', {
    method: 'POST',
    body: JSON.stringify({ 复核记录id: reviewId, 人工类别: newCategory }),
  })
  return await response.json()
}

export async function recalculate(remark = ''): Promise<Credential> {
  return readJson<Credential>('/api/sampling/recalculate', {
    method: 'POST',
    body: JSON.stringify({ remark }),
  })
}

export async function recompareCase(caseCode: string): Promise<RecompareResult> {
  return readJson<RecompareResult>(`/api/sampling/recompare/${encodeURIComponent(caseCode)}`)
}
