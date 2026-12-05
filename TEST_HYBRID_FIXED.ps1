# Compatibility wrapper. TEST_HYBRID.ps1 is the canonical test script.
& (Join-Path $PSScriptRoot "TEST_HYBRID.ps1") @args
exit $LASTEXITCODE
