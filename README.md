# S2-CRM-049 会员空间平台 · 企业权限矩阵与数据范围测试

本仓库是工单 2907（CRM 核心对象 / 企业权限矩阵与数据范围）的交付实现：一个可运行的 FastAPI + SQLAlchemy 2 最小服务，用 IAM 桩构造 7 个角色，按 `crm/permissions/matrix/company.yaml` 参数化生成 77 条权限用例，并内置一条覆盖全部 `/api/crm/` 路由的权限依赖自检。

仓库地址：https://github.com/liaoyuqing/clawhunt-2907-crm-company-permissions

仓库只含虚构数据，不含任何真实企业、个人信息、客户名称或密钥。

## 1. 环境与安装

- Python 3.11+（本机实测 3.11.9）
- 依赖（`requirements.txt`）：fastapi 0.115.6 / SQLAlchemy 2.0.36 / pydantic 2.10.4 / PyYAML 6.0.4 / pytest 8.3.4 / httpx 0.28.1 / uvicorn 0.32.1 / psycopg[binary] 3.2.3（PostgreSQL 驱动，锁定版本）

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
```

数据库：测试默认使用内存 SQLite（无需外部服务），也可整套指向 PostgreSQL 16（见 2.2）；生产按统一技术约定指向 PostgreSQL 16，配置只从环境变量读取：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CRM_DATABASE_URL` | `sqlite+pysqlite:///:memory:` | 生产填 `postgresql+psycopg://<user>:<pwd>@<host>:5432/<db>` |
| `CRM_SEED_DEMO` | `0` | 置 `1` 时 `uvicorn crm.main:app` 启动即写入虚构演示数据 |
| `CLAWHUNT_TEST_DATABASE_URL` | 空 | 仅测试用；设置后 148 条用例整套跑在该库（如 PostgreSQL 16），未设置时用内存 SQLite（见 2.2） |

启动（可选）：`CRM_SEED_DEMO=1 uvicorn crm.main:app --port 8080`，接口前缀 `/api/crm/companies`；身份用请求头 `X-Stub-User: u-view`（IAM 桩，见第 9 节）。

## 2. 运行测试

同一批 148 条用例有两种跑法，断言完全一致；默认无需任何外部服务：

| 模式 | 命令 | 结果 |
| --- | --- | --- |
| 默认：每条用例一个独立内存 SQLite | `python -m pytest -q` | `148 passed`，见 `docs/evidence/pytest.log` |
| 整套指向 PostgreSQL 16（订单目标库） | 设置 `CLAWHUNT_TEST_DATABASE_URL` 后 `python -m pytest -q` | `148 passed`，见 `docs/evidence/pg16-pytest.log`（步骤见 2.2） |

### 2.1 默认：内存 SQLite

```bash
python -m pytest -q
```

真实输出（本机 2026-12-12，Python 3.11.9，无网络依赖；耗时随机器不同，判定看 `148 passed` 与退出码 0）：

```
148 passed in 7.39s
```

用例分布（`pytest --collect-only` 计数，逐条 id 见 `docs/evidence/pytest-collect.log`，运行结果见 `docs/evidence/pytest.log`）：

| 文件 | 条数 | 覆盖 |
| --- | --- | --- |
| `tests/test_company_matrix.py` | 81 | 77 条矩阵用例（7 角色 × 11 端点）+ 4 条矩阵完整性用例 |
| `tests/test_scope_isolation.py` | 35 | 跨 org / 跨站点 404、列表与查重与历史范围、SQL 编译 |
| `tests/test_account_manager_ownership.py` | 9 | AC4 所有权 403 / 200 |
| `tests/test_company_lifecycle.py` | 14 | 健康分、软删/恢复、合并、新建落点、生命周期 |
| `tests/test_route_guard.py` | 9 | AC3 守卫自检（含注入裸路由反向对照、CLI 两种退出码） |
| 合计 | **148** | |

### 2.2 在 PostgreSQL 16 上运行（订单约定的目标库）

整套 148 条用例（含 77 格权限矩阵）可以不改一行断言，直接跑在 PostgreSQL 16 上；`tests/conftest.py` 通过环境变量选择数据库，两种模式跑的是同一批用例。

1. 准备一个专用测试库（示例库名 `clawhunt_2907`）。连接串按 URL 规则编码特殊字符，例如口令中的 `#` 写成 `%23`。
2. 安装依赖（`requirements.txt` 已含锁定版本的 PostgreSQL 驱动 `psycopg[binary]==3.2.3`）：

   ```bash
   python -m pip install -r requirements.txt
   ```

3. 设置测试库环境变量（`CLAWHUNT_TEST_DATABASE_URL` 优先，`TEST_DATABASE_URL` 次之；都不设置时保持内存 SQLite）：

   ```bash
   # Windows PowerShell
   $env:CLAWHUNT_TEST_DATABASE_URL = "postgresql+psycopg://<user>:<password>@<pg-host>:5432/<database>"
   # Linux/macOS
   export CLAWHUNT_TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@<pg-host>:5432/<database>"
   ```

4. 运行整套用例（`-v` 输出逐条 PASSED，`-q` 亦可；判定看 `148 passed` 与退出码 0）：

   ```bash
   python -m pytest -v
   ```

   实测输出（本机 2026-12-12，Python 3.11.9 / psycopg 3.2.3 / PostgreSQL 16.16；完整逐条日志见 `docs/evidence/pg16-pytest.log`）：

   ```
   148 passed in 85.90s (0:01:25)
   ```

建表与隔离方式：本单不含 Alembic 迁移，测试进程在会话开始时用 `Base.metadata.create_all` 在指定库建一次表（只补建缺失的表，不 drop）；每条用例执行前 `TRUNCATE crm_company, crm_company_history` 并重新写入固定种子，所以同一个库可以反复跑，也不会 drop 共享表。默认 SQLite 模式的行为保持不变：每条用例仍是一个独立内存库、单独 seed。

PostgreSQL 上的真实语义核验（日志见 `docs/evidence/pg16-runtime-check.txt`）：

- `crm_company.id` 为原生 `uuid` 主键（`information_schema` 实测 `data_type=uuid`），不是 SQLite 上模拟的 CHAR(32)；
- `Company.name.ilike()` 在 PostgreSQL 方言下编译为 `crm_company.name ILIKE ...`（真实 ILIKE，不是 SQLite 的 LIKE）；
- HTTP 端到端：以 account_manager 新建 `Acme Fictional Ltd` 后，`GET /api/crm/companies/dedup-candidates?name=acme` 返回该企业，大小写不敏感由服务端完成。

## 3. 权限矩阵（由 `company.yaml` 渲染）

图例：`200` 允许读/写成功，`201` 新建成功，`204` 软删成功，`403` 角色无该权限。`{target_id}` 表示演员可见（account_manager 还须本人负责）的企业，`{deleted_id}` 表示已软删企业。

| 端点 | 方法 | 路径 | org_admin | ops_manager | account_manager | sales | finance | viewer | service |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 企业列表 | GET | `/api/crm/companies` | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| 企业详情 | GET | `/api/crm/companies/{target_id}` | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| 新建企业 | POST | `/api/crm/companies` | 201 | 201 | 201 | 403 | 403 | 403 | 403 |
| 修改企业 | PATCH | `/api/crm/companies/{target_id}` | 200 | 200 | 200 | 403 | 403 | 403 | 403 |
| 删除企业（软删） | DELETE | `/api/crm/companies/{target_id}` | 204 | 204 | 403 | 403 | 403 | 403 | 403 |
| 恢复企业 | POST | `/api/crm/companies/{deleted_id}/restore` | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| 生命周期流转 | POST | `/api/crm/companies/{target_id}/lifecycle` | 200 | 200 | 200 | 403 | 403 | 403 | 403 |
| 健康分回写 | POST | `/api/crm/companies/{target_id}/health-score` | 403 | 403 | 403 | 403 | 403 | 403 | 200 |
| 查重候选 | GET | `/api/crm/companies/dedup-candidates?name=示例企业` | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| 合并企业 | POST | `/api/crm/companies/merge` | 200 | 200 | 403 | 403 | 403 | 403 | 403 |
| 企业历史 | GET | `/api/crm/companies/{target_id}/history` | 200 | 200 | 200 | 200 | 200 | 200 | 200 |

矩阵合计 7 × 11 = **77** 条；`tests/test_company_matrix.py` 用 `ENDPOINTS` 逐条参数化，每条断言实际状态码等于 YAML 期望值（不只断言集合大小）：`test_matrix_covers_all_role_endpoint_combinations` 断言 7×11 全覆盖，`test_matrix_covers_every_company_route` 断言矩阵端点集合与 `app.routes` 中 `/api/crm/` 路由集合一一对应（新增端点不补矩阵会直接失败）。

## 4. 404 与 403 的判定顺序

1. **认证**：缺失/未知 `X-Stub-User` → 401。
2. **权限门**（`require("<permission>")`）→ 403：角色不具备该动作权限时直接拒绝，与具体记录无关，因此不泄露记录存在性。service 只被授予读权限与 `company:health_score` 回写权限，新建/修改/删除/恢复/合并/生命周期一律 403。
3. **数据范围**（`apply_company_scope`）→ 404：跨 org、跨 site、不存在、已软删（恢复接口除外）统一返回 `{"detail": "company not found"}`，不区分原因。
4. **所有权**（account_manager 修改/生命周期）→ 403：记录在本 org、本 site 可见，但 `owner_user_id` 不是自己。该判定放在范围 404 之后，因此他人企业的越权修改是 403、越场地企业的修改仍是 404。
5. **落点校验**：新建时显式指定 site 越界 → 403；site 为空的管理员新建未指定 site → 422。

关键点：范围过滤在 SQL 层完成，越权记录根本没有被加载进内存，所以 404 是“查不到”，而不是“查到了再拒绝”。

## 5. `apply_company_scope`

```python
def apply_company_scope(query, user):
    entity = _scoped_entity(query)          # Company / CompanyHistory
    scoped = query.where(entity.org_id == user.org_id)
    if user.role is Role.ORG_ADMIN:
        return scoped                       # org_admin 不受 site 限制
    if not user.site_ids:
        return scoped.where(false())        # 无站点 → 空集，而不是放行
    return scoped.where(entity.site_id.in_(tuple(user.site_ids)))
```

同一函数接入企业详情、列表、查重候选、历史，以及全部写操作前的记录定位（PATCH/DELETE/restore/lifecycle/health-score/merge 的 source 与 target 各查一次）。编译出的 PostgreSQL SQL 由 `test_scope_filters_compile_for_postgresql` 断言（`literal_binds`）：

```sql
SELECT ... FROM crm_company WHERE crm_company.org_id = 'org-alpha' AND crm_company.site_id IN ('site-north')
```

`deleted_at` 过滤不放进 scope 函数，而由 handler 按语义附加：普通读写排除软删，restore 只取软删。

## 6. 路由守卫自检（AC3）

`crm/permissions/guard.py` 递归遍历 app 路由树（兼容 FastAPI 0.165 的 `_IncludedRouter` 挂载方式，同时兼容旧版扁平 `app.routes`），对每个 `/api/crm/` 开头的路由检查依赖树中是否存在 `require()` 标记：

```
$ python -m crm.permissions.guard
CRM routes inspected: 11
  GET /api/crm/companies -> permission=company:list
  POST /api/crm/companies -> permission=company:create
  GET /api/crm/companies/dedup-candidates -> permission=company:dedup
  POST /api/crm/companies/merge -> permission=company:merge
  GET /api/crm/companies/{company_id} -> permission=company:read
  PATCH /api/crm/companies/{company_id} -> permission=company:update
  DELETE /api/crm/companies/{company_id} -> permission=company:delete
  POST /api/crm/companies/{company_id}/restore -> permission=company:restore
  POST /api/crm/companies/{company_id}/lifecycle -> permission=company:lifecycle
  POST /api/crm/companies/{company_id}/health-score -> permission=company:health_score
  GET /api/crm/companies/{company_id}/history -> permission=company:history
routes missing a permission dependency: 0
RESULT: PASS
```

反向对照：

```
$ python -m crm.permissions.guard --inject-probe
probe injected: GET /api/crm/_unguarded_probe (no permission dependency)
CRM routes inspected: 12
  ...（11 条已挂权限路由同上，略）...
  GET /api/crm/_unguarded_probe -> permission=MISSING
routes missing a permission dependency: 1
  - GET /api/crm/_unguarded_probe
RESULT: FAIL
```

`--inject-probe` 时进程以退出码 1 结束，CI 可直接当门禁使用。pytest 版本 `test_guard_fails_when_unguarded_route_injected` 在全新 app 上 `add_api_route` 一条无依赖路由，断言 `missing_permission_routes()` 精确等于该路由、`assert_all_crm_routes_guarded()` 抛 `AssertionError` 且消息含 `1 of 12` 与路由名。另有 `test_guard_flags_authentication_only_route` 证明“只挂认证、不挂权限”同样判失败，`test_guard_ignores_non_crm_routes` 证明非 `/api/crm/` 路由不误报。

## 7. 验收条款对照

| AC | 要求 | 测试函数 | 证据 |
| --- | --- | --- | --- |
| 1 | 每个角色 × 端点组合都有用例且全部通过 | `tests/test_company_matrix.py::test_matrix_case`（77 条，参数来自 `company.yaml`）、`test_matrix_covers_all_role_endpoint_combinations`、`test_matrix_covers_every_company_route` | `docs/evidence/pytest.log`、`docs/evidence/matrix.md` |
| 2 | 越 org、越场地访问企业详情均返回 404 | `test_cross_org_detail_returns_404`（7 个角色逐条参数化）、`test_cross_site_detail_returns_404`（6 组演员×企业）、`test_foreign_org_admin_cannot_read_company`、`test_cross_site_is_404_where_org_admin_gets_200`、`test_list_returns_only_rows_in_scope`、`test_dedup_candidates_are_scoped`、`test_history_cross_org_returns_404` | `docs/evidence/pytest.log` |
| 3 | 临时注册未挂权限依赖的 `/api/crm/` 路由 → 守卫自检失败 | `tests/test_route_guard.py::test_guard_fails_when_unguarded_route_injected`；CLI 对照 `test_guard_cli_negative_control_exit_one` | `docs/evidence/pytest.log`、`docs/evidence/route-guard-negative-control.log` |
| 4 | account_manager 改他人企业 403、改自己 200 | `test_account_manager_cannot_update_another_managers_company`、`test_account_manager_updates_own_company`、`test_reassignment_moves_the_edit_right`、`test_403_is_not_used_for_out_of_site_records` | `docs/evidence/pytest.log` |

两次运行的用例集完全相同：内存 SQLite 与 PostgreSQL 16 各 `148 passed`（`docs/evidence/pytest.log`、`docs/evidence/pg16-pytest.log`），PG 上另做了 uuid 主键与 ILIKE 端到端核验（`docs/evidence/pg16-runtime-check.txt`）。

## 8. 目录结构

```
crm/
  main.py                 应用工厂 create_app(engine=None)
  config.py               仅从环境变量读配置（CRM_*）
  db.py                   引擎/会话，sqlite 与 postgresql 通用
  models.py               Company / CompanyHistory（id/org_id/site_id/created_at/created_by/updated_at/deleted_at）
  schemas.py              请求响应模型（校验在 API 边界）
  seed.py                 虚构种子数据（uuid5 固定 id，可重复运行）
  iam/stub.py             IAM 桩：7 角色 + org_id/site_ids
  permissions/
    scope.py              apply_company_scope()
    deps.py               角色→权限策略 + require()
    guard.py              路由守卫自检 + CLI（--inject-probe）
    matrix/company.yaml   角色 × 端点 → 期望状态码（77 条）
  routers/companies.py    11 个企业端点（含历史、合并、恢复、生命周期、健康分）
  routers/iam.py          /api/iam/me（便于核对身份）
tests/                    148 条用例
scripts/render_matrix.py  YAML → README 矩阵表
scripts/pg16_runtime_check.py  PG 16 运行时核验（uuid 主键、ILIKE、查重端到端）
docs/evidence/            实测日志（SQLite 与 PostgreSQL 16 的 pytest、PG 运行时核验、守卫正向/反向、矩阵渲染、环境）
```

## 9. 对接点与已知边界

- **身份**：`crm/iam/stub.py` 的 `get_current_user` 是 S2-IAM 落地前的桩，从 `X-Stub-User` 头解析出 `UserPrincipal(id, org_id, role, site_ids)`；生产替换为 IAM 令牌校验后返回同一结构即可，`require()` 与 `apply_company_scope()` 不改动。
- **数据库**：生产 PostgreSQL 16（SQLAlchemy 2 + psycopg 3.2.3），通过 `CRM_DATABASE_URL` 注入；测试整套可指向 PG 16（见 2.2），迁移与建表见 9.1。
- **审计**：所有写操作写 `crm_company_history`，`org_id/site_id` 冗余在同一行，历史接口同样套用范围过滤，不存在借历史接口绕过范围的路径。
- **已知边界**：不含字段级权限、不含跨 org 数据共享、不含 SSO；生命周期仅校验枚举值，不实现状态机规则（不在本单范围）。

### 9.1 与 S2-CRM 核心工单的对接：数据库迁移与建表

**本单不含 Alembic 迁移、测试用 `Base.metadata.create_all` 建表。** 集成时请按 S2-CRM 核心工单的 Alembic 迁移建表；本单模型 `crm/models.py`（`Company` / `CompanyHistory`，字段 `id`(UUID)、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`）与核心迁移保持一致，`crm/permissions/scope.py`、`company.yaml` 与 148 条用例不依赖迁移文件本身，核心迁移落库后可直接复用。测试进程的 `create_all` 只补建缺失表、从不 drop，不会改动共享库结构。

## 10. 虚构数据声明

所有企业、用户、org/site 标识均为虚构（如 `示例企业甲（虚构）`），不含任何真实企业信息或个人信息；客户名称未出现在仓库任何文件中。
