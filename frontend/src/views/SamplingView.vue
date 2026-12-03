<template>
  <section class="page sampling-page" data-testid="sampling-page">
    <header class="page-head">
      <div>
        <h2>指标取样凭据</h2>
        <p class="page-desc">
          点开性能指标的误分数字即可核对参与分类的配对案例。凭据是签发当时的不可变快照，
          重复打开旧报告看到的模型结果、人工判定和纳入理由与原数字始终一致。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="refresh-credentials" type="button" @click="loadCredentials()">
          刷新凭据列表
        </button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <!-- 报告（凭据）列表：旧报告入口永久保留 -->
    <h3 class="panel-title">报告列表（只追加，不可变）</h3>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th>凭据编号</th><th>签发时间</th><th>来源</th><th>物流误分笔数</th>
            <th>纳入指标行数</th><th>指标排除行数</th><th>附注</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="credential in credentials"
            :key="credential.凭据编号"
            :data-testid="`credential-row-${credential.凭据编号}`"
            :class="{ active: credential.凭据编号 === selectedCode }"
          >
            <td>{{ credential.凭据编号 }}</td>
            <td>{{ credential.签发时间 }}</td>
            <td>{{ credential.来源 }}</td>
            <td>
              <button
                class="link stat-link"
                type="button"
                :data-testid="`open-evidence-${credential.凭据编号}`"
                @click="openCredential(credential.凭据编号)"
              >
                {{ credential.统计.物流误分笔数 }}
              </button>
            </td>
            <td>{{ credential.统计.纳入指标行数 }}</td>
            <td>{{ credential.统计.指标排除行数 }}</td>
            <td>{{ credential.附注 }}</td>
            <td>
              <button class="link" type="button" @click="openCredential(credential.凭据编号)">
                打开回查
              </button>
            </td>
          </tr>
          <tr v-if="!credentials.length">
            <td colspan="8" class="empty-state">暂无取样凭据</td>
          </tr>
        </tbody>
      </table>
    </div>

    <template v-if="selectedCredential">
      <!-- 数字区：每个数字都来自同一张凭据，保证同一报告回查和数字对得上 -->
      <div class="stat-row" data-testid="credential-stats">
        <article class="stat-card">
          <span class="stat-label">比较数据行数</span>
          <strong class="stat-value">{{ selectedCredential.统计.比较数据行数 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">已配对行数</span>
          <strong class="stat-value">{{ selectedCredential.统计.已配对行数 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">纳入指标行数</span>
          <strong class="stat-value">{{ selectedCredential.统计.纳入指标行数 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">指标排除行数</span>
          <strong class="stat-value">{{ selectedCredential.统计.指标排除行数 }}</strong>
        </article>
        <article class="stat-card highlight">
          <span class="stat-label">物流误分笔数（点开核对各行）</span>
          <strong>
            <button
              class="link stat-link stat-value"
              type="button"
              data-testid="misclass-stat"
              @click="showMisclassOnly"
            >
              {{ selectedCredential.统计.物流误分笔数 }}
            </button>
          </strong>
        </article>
      </div>

      <div class="credential-meta">
        正在回查凭据 <strong>{{ selectedCredential.凭据编号 }}</strong>
        （{{ selectedCredential.签发时间 }} 签发，来源：{{ selectedCredential.来源 }}）
      </div>

      <!-- 筛选与口径切换 -->
      <form class="filter-bar" @submit.prevent="applyEvidenceFilter">
        <label class="filter-item">
          <span>案例编号筛选/定位</span>
          <input
            v-model="caseFilter"
            data-testid="evidence-case-filter"
            placeholder="如 CASE-1004"
          />
        </label>
        <button class="btn" data-testid="evidence-query" type="submit">查询定位</button>
        <button class="btn ghost" type="button" @click="resetEvidenceFilter">重置条件</button>
        <label class="check-item">
          <input v-model="showAllRows" data-testid="toggle-all-rows" type="checkbox" @change="reloadEvidence" />
          显示全部比较行（含无右侧记录等被指标排除的行）
        </label>
      </form>

      <!-- 明细：每行都带纳入理由，行数与上方数字同源 -->
      <div class="table-scroll" data-testid="evidence-table">
        <table class="data-table">
          <thead>
            <tr>
              <th>案例编号</th><th>模型版本</th><th>模型类别</th><th>置信度</th>
              <th>人工类别</th><th>已配对</th><th>纳入指标</th><th>误分</th>
              <th>纳入理由</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in evidenceRows"
              :key="row.案例编号"
              :data-testid="`evidence-row-${row.案例编号}`"
              :class="{ focused: row.案例编号 === caseFilter }"
            >
              <td>{{ row.案例编号 }}</td>
              <td>{{ row.模型版本 || '—' }}</td>
              <td>{{ row.模型类别 || '—' }}</td>
              <td>{{ row.置信度 ?? '—' }}</td>
              <td>{{ row.人工类别 || '（无右侧记录）' }}</td>
              <td>{{ row.已配对 ? '是' : '否' }}</td>
              <td>{{ row.纳入指标 ? '是' : '否' }}</td>
              <td>
                <span :class="['badge', row.误分 ? 'badge-bad' : 'badge-ok']">
                  {{ row.误分 ? '误分' : '—' }}
                </span>
              </td>
              <td class="reason-cell">{{ row.纳入理由 }}</td>
              <td>
                <button
                  class="link"
                  type="button"
                  :data-testid="`detail-${row.案例编号}`"
                  @click="openDetail(row)"
                >
                  详情/重新对比
                </button>
              </td>
            </tr>
            <tr v-if="!evidenceRows.length">
              <td colspan="10" class="empty-state">当前筛选下没有匹配的样本</td>
            </tr>
          </tbody>
        </table>
      </div>
      <footer class="page-foot">
        <span data-testid="evidence-count">本表明细 {{ evidenceRows.length }} 行，与凭据数字同源加载</span>
      </footer>
    </template>

    <!-- 当下模型对比：读当前数据，支持案例筛选和定位 -->
    <h3 class="panel-title">当下模型对比（当前数据的误分列表）</h3>
    <form class="filter-bar" @submit.prevent="loadCurrentMisclass">
      <label class="filter-item">
        <span>案例编号筛选</span>
        <input v-model="currentCaseFilter" data-testid="current-case-filter" placeholder="如 CASE-1002" />
      </label>
      <button class="btn" data-testid="current-query" type="submit">查询</button>
      <button class="btn ghost" type="button" @click="resetCurrentFilter">重置</button>
    </form>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr><th>案例编号</th><th>模型类别</th><th>人工类别</th><th>误分</th><th>纳入理由</th><th>操作</th></tr>
        </thead>
        <tbody>
          <tr
            v-for="row in currentMisclassRows"
            :key="row.案例编号"
            :data-testid="`current-row-${row.案例编号}`"
            :class="{ focused: row.案例编号 === currentCaseFilter }"
          >
            <td>{{ row.案例编号 }}</td>
            <td>{{ row.模型类别 }}</td>
            <td>{{ row.人工类别 }}</td>
            <td><span class="badge badge-bad">误分</span></td>
            <td class="reason-cell">{{ row.纳入理由 }}</td>
            <td>
              <button class="link" type="button" @click="openDetail(row)">详情/重新对比</button>
            </td>
          </tr>
          <tr v-if="!currentMisclassRows.length">
            <td colspan="6" class="empty-state">当下没有误分记录</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 一行详情：重新发起当下模型对比，可在此更正人工类别并整单重算 -->
    <div v-if="detailOpen" class="modal-backdrop" data-testid="detail-modal" @click.self="closeDetail">
      <div class="modal detail-modal">
        <h3>案例详情 · {{ detailCase }}</h3>
        <p v-if="detailMessage" class="error-text" role="alert">{{ detailMessage }}</p>

        <template v-if="recompare">
          <h4>当下模型对比</h4>
          <dl v-if="recompare.当前比较行" class="detail-grid" data-testid="current-comparison">
            <dt>模型类别</dt><dd>{{ recompare.当前比较行.模型类别 }}</dd>
            <dt>置信度</dt><dd>{{ recompare.当前比较行.置信度 }}</dd>
            <dt>人工类别</dt><dd>{{ recompare.当前比较行.人工类别 || '（无右侧记录）' }}</dd>
            <dt>已配对</dt><dd>{{ recompare.当前比较行.已配对 ? '是' : '否' }}</dd>
            <dt>当前是否误分</dt>
            <dd>
              <span :class="['badge', recompare.当前比较行.误分 ? 'badge-bad' : 'badge-ok']">
                {{ recompare.当前比较行.误分 ? '误分' : '非误分' }}
              </span>
            </dd>
            <dt>纳入理由</dt><dd class="reason-cell">{{ recompare.当前比较行.纳入理由 }}</dd>
            <dt>当下误分总数</dt><dd>{{ recompare.当前误分总数 }}</dd>
          </dl>

          <h4>各报告凭据中的历史判定（旧报告原数据保留）</h4>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr><th>凭据编号</th><th>签发时间</th><th>模型类别</th><th>人工类别</th><th>误分</th><th>纳入理由</th></tr>
              </thead>
              <tbody>
                <tr v-for="item in recompare.历史凭据记录" :key="item.凭据编号" :data-testid="`history-${item.凭据编号}`">
                  <td>{{ item.凭据编号 }}</td>
                  <td>{{ item.签发时间 }}</td>
                  <td>{{ item.模型类别 }}</td>
                  <td>{{ item.人工类别 || '（无右侧记录）' }}</td>
                  <td>
                    <span :class="['badge', item.误分 ? 'badge-bad' : 'badge-ok']">
                      {{ item.误分 ? '误分' : '非误分' }}
                    </span>
                  </td>
                  <td class="reason-cell">{{ item.纳入理由 }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <form v-if="detailReviewId" class="correct-form" @submit.prevent="submitCorrection">
            <h4>更正人工类别后整单重算</h4>
            <label class="create-field">
              <span>人工最终类别</span>
              <select v-model="correctionCategory" data-testid="correction-category">
                <option value="物流">物流</option>
                <option value="非物流">非物流</option>
              </select>
            </label>
            <div class="page-actions">
              <button class="btn" type="button" data-testid="recompare-now" @click="refreshRecompare">
                重新对比
              </button>
              <button class="btn primary" type="submit" data-testid="submit-correction" :disabled="busy">
                {{ busy ? '提交中…' : '更正并重算' }}
              </button>
              <button class="btn ghost" type="button" @click="closeDetail">关闭</button>
            </div>
          </form>
          <div v-else class="page-actions">
            <button class="btn" type="button" data-testid="recompare-now" @click="refreshRecompare">重新对比</button>
            <button class="btn ghost" type="button" @click="closeDetail">关闭</button>
          </div>
        </template>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  correctReview,
  fetchCredentials,
  fetchEvidence,
  fetchMisclassifications,
  recalculate,
  recompareCase,
} from '@/api/sampling'
import type {
  ComparisonRow,
  Credential,
  Evidence,
  Misclassifications,
  RecompareResult,
} from '@/api/sampling'

const credentials = ref<Credential[]>([])
const selectedCode = ref('')
const evidence = ref<Evidence | null>(null)
const caseFilter = ref('')
const showAllRows = ref(false)

const currentMisclass = ref<Misclassifications | null>(null)
const currentCaseFilter = ref('')

const detailOpen = ref(false)
const detailCase = ref('')
const detailReviewId = ref<number | null>(null)
const recompare = ref<RecompareResult | null>(null)
const correctionCategory = ref('物流')
const busy = ref(false)
const errorMessage = ref('')
const detailMessage = ref('')

const selectedCredential = computed(() =>
  credentials.value.find((item) => item.凭据编号 === selectedCode.value) ?? null,
)
const evidenceRows = computed<ComparisonRow[]>(() => evidence.value?.比较行 ?? [])
const currentMisclassRows = computed<ComparisonRow[]>(() => currentMisclass.value?.比较行 ?? [])

async function loadCredentials(preferCode = selectedCode.value) {
  errorMessage.value = ''
  try {
    credentials.value = await fetchCredentials()
    const target = credentials.value.find((item) => item.凭据编号 === preferCode)
    selectedCode.value = target ? target.凭据编号 : (credentials.value[0]?.凭据编号 ?? '')
    if (selectedCode.value) await reloadEvidence()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '凭据列表读取失败'
  }
}

async function openCredential(code: string) {
  caseFilter.value = ''
  showAllRows.value = false
  selectedCode.value = code
  await reloadEvidence()
}

async function reloadEvidence() {
  if (!selectedCode.value) return
  errorMessage.value = ''
  try {
    evidence.value = await fetchEvidence(selectedCode.value, {
      caseCode: caseFilter.value.trim(),
      allRows: showAllRows.value,
    })
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '凭据明细读取失败'
  }
}

function showMisclassOnly() {
  caseFilter.value = ''
  showAllRows.value = false
  void reloadEvidence()
}

function applyEvidenceFilter() {
  void reloadEvidence()
}

function resetEvidenceFilter() {
  caseFilter.value = ''
  showAllRows.value = false
  void reloadEvidence()
}

async function loadCurrentMisclass() {
  errorMessage.value = ''
  try {
    currentMisclass.value = await fetchMisclassifications({
      caseCode: currentCaseFilter.value.trim(),
      focusCase: currentCaseFilter.value.trim(),
    })
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '当下误分列表读取失败'
  }
}

function resetCurrentFilter() {
  currentCaseFilter.value = ''
  void loadCurrentMisclass()
}

async function openDetail(row: ComparisonRow) {
  detailOpen.value = true
  detailCase.value = row.案例编号
  detailReviewId.value = row.复核记录id
  detailMessage.value = ''
  correctionCategory.value = row.人工类别 || '物流'
  await refreshRecompare()
}

async function refreshRecompare() {
  detailMessage.value = ''
  try {
    recompare.value = await recompareCase(detailCase.value)
  } catch (error) {
    detailMessage.value = error instanceof Error ? error.message : '重新对比失败'
  }
}

function closeDetail() {
  detailOpen.value = false
  recompare.value = null
  detailMessage.value = ''
}

async function submitCorrection() {
  if (detailReviewId.value === null) return
  busy.value = true
  detailMessage.value = ''
  try {
    // 更正只影响当前数据；随后整单重算签发新凭据，数字、明细、纳入理由同源刷新。
    const result = await correctReview(detailReviewId.value, correctionCategory.value)
    if (!result.ok) throw new Error(result.message)
    const newCredential = await recalculate(
      `质检员在案例 ${detailCase.value} 详情页更正人工类别后重算`,
    )
    await loadCredentials(newCredential.凭据编号)
    await loadCurrentMisclass()
    await refreshRecompare()
  } catch (error) {
    detailMessage.value = error instanceof Error ? error.message : '更正重算失败'
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await loadCredentials()
  await loadCurrentMisclass()
})
</script>

<style scoped>
.panel-title {
  margin: 22px 0 10px;
  font-size: 16px;
}
.credential-meta {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px;
  margin-bottom: 12px;
}
.stat-card.highlight {
  border-top-color: #ab6e29;
  background: #fff8ef;
}
.stat-link {
  font: inherit;
  font-size: inherit;
  font-weight: 700;
  text-decoration: underline;
}
tr.active {
  background: #eef4ef;
}
tr.focused {
  background: #fff3d6;
}
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  white-space: nowrap;
}
.badge-bad {
  background: #fde2e1;
  color: #b42318;
}
.badge-ok {
  background: #dcf5e3;
  color: #176b3a;
}
.reason-cell {
  min-width: 18em;
  color: #344e40;
}
.check-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--muted);
}
.detail-modal {
  width: min(880px, 100%);
}
.detail-modal h4 {
  margin: 16px 0 8px;
  font-size: 14px;
}
.detail-grid {
  display: grid;
  grid-template-columns: 120px 1fr 120px 1fr;
  gap: 6px 12px;
  margin: 0 0 8px;
  background: #fafbfc;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
}
.detail-grid dt {
  color: var(--muted);
  font-size: 12px;
}
.detail-grid dd {
  margin: 0;
  font-size: 13px;
}
.correct-form {
  margin-top: 14px;
  border-top: 1px solid var(--border);
  padding-top: 12px;
}
.correct-form select {
  font: inherit;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 8px;
  min-width: 160px;
}
</style>
