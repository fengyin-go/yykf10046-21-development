# 案例归因台

本地文本分类模型根据标注案例判断问题归属类别，展示判断依据，并将低置信度预测交给人工复核。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/views/SamplingView.vue       指标取样凭据回查页（误分数字点入）
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/sampling.py  指标取样凭据：签发/回查/更正/重算/重新对比
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/sampling.py 配对、纳入理由、不可变凭据快照
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库、示例数据与只追加凭据表
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 案例登记 | `case` | 案例 | 案例描述、收集渠道、收件日期 |
| 分类树 | `category` | 类别 | 类别名称、父级类别、判定说明 |
| 标注样本 | `annotation` | 标注样本 | 案例编号、标注类别、标注人员 |
| 模型版本 | `model` | 模型版本 | 版本号、训练日期、训练样本数 |
| 预测结果 | `prediction` | 预测结果 | 案例编号、预测类别、置信度 |
| 置信度规则 | `confidence` | 置信度规则 | 规则名称、最低阈值、适用类别 |
| 人工复核 | `review` | 人工复核 | 预测编号、复核人员、复核意见 |
| 纠错反馈 | `feedback` | 纠错反馈 | 预测编号、错误说明、正确类别 |
| 性能指标 | `metric` | 性能指标 | 指标名称、当前值、基线值 |
| 实体提取 | `entity` | 实体提取 | 案例编号、实体名称、实体类型 |
| 关键词映射 | `keyword` | 关键词映射 | 关键词、映射类别、权重系数 |
| 批量处理 | `batch` | 批量处理 | 任务名称、案例数量、开始时间 |
| 数据来源 | `source` | 数据来源 | 来源名称、来源类型、接入方式 |
| 导出报告 | `export` | 导出报告 | 报告名称、时间范围、包含类别 |
| 审计追踪 | `audit` | 审计追踪 | 操作时间、操作类型、操作人员 |
| 阈值配置 | `threshold` | 阈值配置 | 配置名称、阈值参数、生效范围 |
| 重训触发 | `retrain` | 重训触发 | 触发原因、触发时间、新增样本数 |
| 对比视图 | `comparison` | 对比视图 | 对比名称、版本A、版本B |
| 标签建议 | `tag` | 标签建议 | 案例编号、建议标签、关联案例 |
| 超时提醒 | `overdue` | 超时提醒 | 案例编号、超时时长、提醒次数 |

## 指标取样凭据（误分核对）

性能指标的误分数字提供直达配对案例的入口。前端「指标取样凭据」页（`/sampling`，
也可从性能指标页「打开指标取样凭据」进入）与后端 `app/routers/sampling.py` 配套：

- **配对口径**：预测结果为左侧、人工复核为右侧，按案例编号配对。无右侧记录留在比较
  数据里但被指标排除，不会混进误分明细；每行都带「纳入理由」。
- **不可变快照**：每张凭据保存签发当时的模型结果、人工判定、统计数字和各行理由，
  存在独立的只追加表 `sampling_credentials`，不随业务记录变更。重复打开旧报告看到的
  永远是原数据，数字与明细同源、对得上。
- **更正与重算**：在案例详情页更正一条人工类别后重算，会签发新凭据并回写性能指标
  当前值；旧凭据原样保留，新旧报告可对照，被更正的一行可在两边核对。
- **重新对比**：从任一行详情页可重新发起当下模型对比，同时列出该案例在各历史凭据里
  的判定。误分列表支持按案例编号筛选与定位。

主要接口（前缀 `/api/sampling`）：

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/credentials` | 凭据列表（只追加） |
| POST | `/credentials` | 对当下数据手动签发凭据 |
| GET | `/credentials/{code}` | 回查凭据完整快照（原数字+各行理由） |
| GET | `/credentials/{code}/evidence` | 凭凭据查样本，支持 `case_code` 筛选、`all_rows` 含排除行 |
| GET | `/misclassifications` | 当下误分列表，支持 `case_code` 筛选与 `focus_case` 定位 |
| POST | `/reviews/correct` | 更正一条人工类别（不动历史凭据，写审计追踪） |
| POST | `/recalculate` | 更正后重算，签发新凭据并回写指标当前值 |
| GET | `/recompare/{case_code}` | 单行重新发起当下模型对比，附历史凭据判定 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
