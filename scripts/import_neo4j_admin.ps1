param(
    [string]$Neo4jHome = $env:NEO4J_HOME,
    [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
)

$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$envFile = Join-Path $ProjectRoot ".env"
if (-not (Test-Path $envFile)) {
    throw ".env 不存在: $envFile"
}

Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
    $parts = $_ -split '=', 2
    if ($parts.Count -eq 2) {
        [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
    }
}

if (-not $Neo4jHome) {
    throw "请传入 -Neo4jHome 或先设置 NEO4J_HOME"
}

$database = if ($env:NEO4J_DATABASE) { $env:NEO4J_DATABASE } else { "neo4j" }
$importDir = (Resolve-Path (Join-Path $ProjectRoot "data\neo4j_import")).Path
$adminCmd = Join-Path $Neo4jHome "bin\neo4j-admin.bat"
$databaseDir = Join-Path $Neo4jHome "data\databases\$database"
$transactionsDir = Join-Path $Neo4jHome "data\transactions\$database"

if (-not (Test-Path $adminCmd)) {
    throw "未找到 neo4j-admin.bat: $adminCmd"
}

if (-not (Test-Path $importDir)) {
    throw "未找到导入目录: $importDir，请先运行 scripts/generate_insurance_seed_data.py"
}

if (-not (Test-Path (Join-Path $importDir "companies.csv"))) {
    throw "未找到英文节点文件，请先重新运行 scripts/generate_insurance_seed_data.py"
}

Write-Host "请先确保 Neo4j 服务已停止，并删除目标数据库旧目录后再执行导入。" -ForegroundColor Yellow
Write-Host "即将导入数据库: $database" -ForegroundColor Cyan
Write-Host "导入目录: $importDir" -ForegroundColor Cyan

if (Test-Path $databaseDir) {
    Write-Host "删除旧数据库目录: $databaseDir" -ForegroundColor Yellow
    Remove-Item $databaseDir -Recurse -Force
}

if (Test-Path $transactionsDir) {
    Write-Host "删除旧事务目录: $transactionsDir" -ForegroundColor Yellow
    Remove-Item $transactionsDir -Recurse -Force
}

$args = @(
  "database", "import", "full", $database,
  "--overwrite-destination=true",
  "--trim-strings=true",
  "--verbose",
  "--nodes=$importDir\companies.csv",
  "--nodes=$importDir\categories.csv",
  "--nodes=$importDir\products.csv",
  "--nodes=$importDir\customers.csv",
  "--nodes=$importDir\accounts.csv",
  "--nodes=$importDir\policies.csv",
  "--nodes=$importDir\premium_schedules.csv",
  "--nodes=$importDir\claims.csv",
  "--relationships=$importDir\company_offers_product.csv",
  "--relationships=$importDir\product_belongs_category.csv",
  "--relationships=$importDir\customer_has_account.csv",
  "--relationships=$importDir\customer_owns_policy.csv",
  "--relationships=$importDir\policy_based_on_product.csv",
  "--relationships=$importDir\policy_has_premium.csv",
  "--relationships=$importDir\account_pays_for_policy.csv",
  "--relationships=$importDir\customer_filed_claim.csv",
  "--relationships=$importDir\claim_for_policy.csv"
)

Write-Host "开始执行 neo4j-admin import full ..." -ForegroundColor Cyan
& $adminCmd @args

if ($LASTEXITCODE -ne 0) {
    throw "neo4j-admin 导入失败，退出码: $LASTEXITCODE"
}

Write-Host "导入完成。请重新启动 Neo4j 服务。" -ForegroundColor Green
