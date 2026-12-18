# Run the test suite from the repository root.
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)
python -m pytest -q
