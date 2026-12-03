# Daily run for Windows: collect new leads, then classify them with the local AI.
# No SSH tunnel is needed: both scripts talk to n8n through its HTTPS domain,
# and classify.py talks to Ollama on this PC.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

& .\.venv\Scripts\python.exe collect.py @args
if ($LASTEXITCODE -ne 0) { Write-Warning "collect.py exited with $LASTEXITCODE; classifying what is already queued" }

& .\.venv\Scripts\python.exe classify.py
