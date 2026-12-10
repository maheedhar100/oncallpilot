<#
OnCallPilot launcher (Windows PowerShell).
  .\run.ps1 setup      # create .venv and install requirements
  .\run.ps1 shopsim    # ShopSim API on :8001
  .\run.ps1 ui         # Streamlit Incident Console (in-process ShopSim unless SHOPSIM_URL is set)
  .\run.ps1 all        # ShopSim in a new window + UI pointed at it
  .\run.ps1 cli <scenario>   # headless run, auto-approves (e.g. bad_deploy)
  .\run.ps1 index      # (re)build the knowledge index
  .\run.ps1 eval       # run eval suite -> eval/results.md + eval/results_chart.png
  .\run.ps1 test       # pytest
#>
param([string]$cmd = "ui", [string]$arg = "")
$ErrorActionPreference = "Stop"
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Set-Location $PSScriptRoot
switch ($cmd) {
  "setup"   { if (-not (Test-Path $py)) { python -m venv .venv }; & $py -m pip install -r requirements.txt }
  "shopsim" { & $py -m uvicorn shopsim.main:app --port 8001 }
  "ui"      { & $py -m streamlit run ui/streamlit_app.py }
  "all"     {
      Start-Process -FilePath $py -ArgumentList "-m","uvicorn","shopsim.main:app","--port","8001"
      $env:SHOPSIM_URL = "http://127.0.0.1:8001"
      & $py -m streamlit run ui/streamlit_app.py
  }
  "cli"     { if ($arg -eq "") { $arg = "bad_deploy" }; & $py -m app.cli --scenario $arg }
  "index"   { & $py -m app.rag.index --rebuild }
  "eval"    { & $py -m eval.run_eval }
  "test"    { & $py -m pytest -q }
  default   { Write-Host "unknown command '$cmd'"; Get-Help $PSCommandPath }
}
