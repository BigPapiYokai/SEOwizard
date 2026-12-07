$files = @(
  "build_exe.py",
  "check_pyinstaller.py",
  "debug_analyze.py",
  "debug_crawl.py",
  "make_icon.py",
  "make_shortcut.ps1",
  "payload.json",
  "robots_check.py",
  "test_flow.py",
  "test_static.py",
  "SEOwizard.spec",
  "seo_wizard.spec"
)
foreach ($f in $files) {
  if (Test-Path $f) {
    Remove-Item $f -Force
    Write-Host "Removed $f"
  }
}
if (Test-Path "build") { Remove-Item "build" -Recurse -Force; Write-Host "Removed build" }
Write-Host "Cleanup done"
