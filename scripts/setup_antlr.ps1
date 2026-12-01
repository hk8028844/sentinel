# Regenerates the Sentinel parser from src/sentinel/dsl/Sentinel.g4.
# Requires: Java 8 or newer, ANTLR 4.9.3.
# Usage (from the repo root):  .\scripts\setup_antlr.ps1

$ErrorActionPreference = "Stop"

$AntlrVersion = "4.9.3"
$ToolsDir = Join-Path $PSScriptRoot "..\tools"
$Jar = Join-Path $ToolsDir "antlr-$AntlrVersion-complete.jar"
$GrammarDir = Join-Path $PSScriptRoot "..\src\sentinel\dsl"

# 1. Check Java
if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
    Write-Error "Java not found. Install a JDK (8 or newer) and reopen PowerShell."
}

# 2. Download the jar if it is missing
if (-not (Test-Path $Jar)) {
    New-Item -ItemType Directory -Force $ToolsDir | Out-Null
    $Url = "https://www.antlr.org/download/antlr-$AntlrVersion-complete.jar"
    Write-Host "Downloading ANTLR $AntlrVersion ..."
    Invoke-WebRequest -Uri $Url -OutFile $Jar
}

# 3. Generate the Python parser, lexer, listener and visitor
Push-Location $GrammarDir
try {
    java -jar $Jar -Dlanguage=Python3 -visitor Sentinel.g4
    Write-Host "Parser generated in $GrammarDir"
} finally {
    Pop-Location
}