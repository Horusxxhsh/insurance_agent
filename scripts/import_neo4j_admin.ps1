param(
    [string]$Neo4jHome = $env:NEO4J_HOME,
    [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
)

$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$envFile = Join-Path $ProjectRoot ".env"
if (-not (Test-Path $envFile)) {
    throw ".env not found: $envFile"
}

Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
    $parts = $_ -split '=', 2
    if ($parts.Count -eq 2) {
        [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
    }
}

if (-not $Neo4jHome) {
    throw "Please pass -Neo4jHome or set NEO4J_HOME first."
}

$database = if ($env:NEO4J_DATABASE) { $env:NEO4J_DATABASE } else { "neo4j" }
$importDir = (Resolve-Path (Join-Path $ProjectRoot "data\neo4j_import")).Path
$adminCmd = Join-Path $Neo4jHome "bin\neo4j-admin.bat"
$databaseDir = Join-Path $Neo4jHome "data\databases\$database"
$transactionsDir = Join-Path $Neo4jHome "data\transactions\$database"

if (-not (Test-Path $adminCmd)) {
    throw "neo4j-admin.bat not found: $adminCmd"
}

if (-not (Test-Path $importDir)) {
    throw "Import directory not found: $importDir. Run scripts/generate_insurance_seed_data.py first."
}

if (-not (Test-Path (Join-Path $importDir "companies.csv"))) {
    throw "Seed CSV files not found. Run scripts/generate_insurance_seed_data.py first."
}

Write-Host "Make sure the Neo4j service is stopped before importing." -ForegroundColor Yellow
Write-Host "Target database: $database" -ForegroundColor Cyan
Write-Host "Import directory: $importDir" -ForegroundColor Cyan

if (Test-Path $databaseDir) {
    Write-Host "Removing existing database directory: $databaseDir" -ForegroundColor Yellow
    Remove-Item -LiteralPath $databaseDir -Recurse -Force
}

if (Test-Path $transactionsDir) {
    Write-Host "Removing existing transaction directory: $transactionsDir" -ForegroundColor Yellow
    Remove-Item -LiteralPath $transactionsDir -Recurse -Force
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

Write-Host "Running neo4j-admin import full ..." -ForegroundColor Cyan
& $adminCmd @args

if ($LASTEXITCODE -ne 0) {
    throw "neo4j-admin import failed with exit code: $LASTEXITCODE"
}

Write-Host "Import completed. Start the Neo4j service again." -ForegroundColor Green
