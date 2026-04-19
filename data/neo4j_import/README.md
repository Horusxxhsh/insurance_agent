# Neo4j 批量导入数据

本目录存放 `neo4j-admin database import full` 使用的 CSV 数据。

## 生成数据

在项目根目录执行：

```powershell
$env:PYTHONPATH='src'
python .\scripts\generate_insurance_seed_data.py
```

会生成以下节点文件：

- `保险公司.csv`
- `保险类别.csv`
- `保险产品.csv`
- `用户.csv`
- `账户.csv`
- `保单.csv`
- `保费计划.csv`
- `理赔.csv`

同时也会生成一套英文文件名，供 `neo4j-admin` 更稳定导入：

- `companies.csv`
- `categories.csv`
- `products.csv`
- `customers.csv`
- `accounts.csv`
- `policies.csv`
- `premium_schedules.csv`
- `claims.csv`

以及关系文件：

- `company_offers_product.csv`
- `product_belongs_category.csv`
- `customer_has_account.csv`
- `customer_owns_policy.csv`
- `policy_based_on_product.csv`
- `policy_has_premium.csv`
- `account_pays_for_policy.csv`
- `customer_filed_claim.csv`
- `claim_for_policy.csv`

## 批量导入

1. 先停止 Neo4j 服务
2. 执行：

```powershell
.\scripts\import_neo4j_admin.ps1 -Neo4jHome 'C:\Program Files\Neo4j\relate-data\dbmss\dbms-xxxx'
```

或提前设置：

```powershell
$env:NEO4J_HOME='C:\Program Files\Neo4j\relate-data\dbmss\dbms-xxxx'
.\scripts\import_neo4j_admin.ps1
```

3. 导入完成后重启 Neo4j 服务

说明：

- 脚本会自动读取项目根目录 `.env`
- 脚本会自动使用绝对路径传给 `neo4j-admin`
- 脚本会在导入前删除旧的 `data/databases/<database>` 与 `data/transactions/<database>` 目录
- 执行前仍需确保 Neo4j 服务已经停止

## 图谱模型

- `InsuranceCompany` `-[:OFFERS]->` `InsuranceProduct`
- `InsuranceProduct` `-[:BELONGS_TO]->` `InsuranceCategory`
- `Customer` `-[:HAS_ACCOUNT]->` `Account`
- `Customer` `-[:OWNS]->` `Policy`
- `Policy` `-[:BASED_ON]->` `InsuranceProduct`
- `Policy` `-[:HAS_PREMIUM]->` `PremiumSchedule`
- `Account` `-[:PAYS_FOR]->` `Policy`
- `Customer` `-[:FILED]->` `Claim`
- `Claim` `-[:FOR_POLICY]->` `Policy`
