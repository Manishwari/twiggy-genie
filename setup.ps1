param([switch]$Postgres)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Run-Checked {
    param([scriptblock]$Command)
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Setup command failed with exit code $LASTEXITCODE" }
}
Run-Checked { uv sync }
if ($Postgres) {
    Run-Checked { uv run python -m scripts.setup_env --postgres }
    Run-Checked { docker compose up -d --wait }
} else {
    Run-Checked { uv run python -m scripts.setup_env }
}
Run-Checked { uv run alembic upgrade head }
Run-Checked { uv run python -m scripts.seed_data }
Write-Host 'Setup finished. Start the API: uv run uvicorn app.main:app --port 8001'
Write-Host 'In a second terminal: uv run streamlit run frontend/app.py'
