# 权限矩阵渲染结果（company.yaml）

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

roles=7 endpoints=11 cases=77
