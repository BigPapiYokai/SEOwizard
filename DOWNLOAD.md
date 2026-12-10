# 🖥️ SEOwizard Desktop — v2.0.0

This branch contains the **desktop build** of SEOwizard: a single-file,
windowed Windows EXE (PyInstaller `--onefile`). No Python installation needed.

## Download & run

1. Download [`releases/SEOwizard-Desktop-v2.0.0.exe`](releases/SEOwizard-Desktop-v2.0.0.exe)
   (or grab it from the [v2.0.0 GitHub Release](https://github.com/BigPapiYokai/SEOwizard/releases/tag/v2.0.0)).
2. Double-click the EXE — the dashboard opens in your default browser.
3. It finds a free port automatically if 8000 is busy (see the console-less
   window URL in your browser tab).
4. Scan history is saved in a `data/` folder next to the EXE.

## Notes

- Windows 10/11, 64-bit.
- First launch takes a few seconds (the EXE unpacks itself).
- To stop the app, close its browser tab and end the EXE process
  (Task Manager → SEOwizard-Desktop).
- Prefer a USB-friendly folder build instead? See the
  [`portable`](https://github.com/BigPapiYokai/SEOwizard/tree/portable) branch.
- Source code lives on [`main`](https://github.com/BigPapiYokai/SEOwizard).
