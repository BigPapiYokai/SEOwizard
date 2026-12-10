# 🎒 SEOwizard Portable — v2.0.0

This branch contains the **portable build** of SEOwizard: a PyInstaller
`--onedir` folder zipped up, ready to drop on a USB stick or anywhere else.
No Python installation needed, nothing installed system-wide.

## Download & run

1. Download [`releases/SEOwizard-Portable-v2.0.0.zip`](releases/SEOwizard-Portable-v2.0.0.zip)
   (or grab it from the [v2.0.0 GitHub Release](https://github.com/BigPapiYokai/SEOwizard/releases/tag/v2.0.0)).
2. Unzip it anywhere — USB stick, Desktop, a `tools` folder…
3. Run `SEOwizard-Portable-v2.0.0\SEOwizard-Portable-v2.0.0.exe` inside the
   unzipped folder. The dashboard opens in your default browser.
4. It finds a free port automatically if 8000 is busy.
5. Scan history is saved in a `data/` folder **next to the EXE**, so your
   history travels with the portable copy. Delete that folder to reset.

## Notes

- Windows 10/11, 64-bit. Keep the whole folder together — the EXE needs its
  `_internal` folder beside it.
- To stop the app, end the EXE process (Task Manager → SEOwizard-Portable).
- Prefer a single EXE file instead? See the
  [`desktop`](https://github.com/BigPapiYokai/SEOwizard/tree/desktop) branch.
- Source code lives on [`main`](https://github.com/BigPapiYokai/SEOwizard).
