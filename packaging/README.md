# Packaging

## Linux

```sh
./packaging/build_linux.sh
```

Output:

- `dist/nervepet_1.7.0+models_amd64.deb` — 单一主包，内含唯一固定模型
  Pythia-70M、`llama-server` 和程序本体；没有模型导入/ONNX，也没有 AI 菜单切换。

约 78 MB。包内模型位于 `/usr/share/nervepet/models/`，只读；软件不再扫描
用户模型目录。NO ONNX dependency, no `python3-onnxruntime` requirement.

The `.deb` is the standard Ubuntu package. It still needs the system
GTK/PyGObject/cairo/Pillow/Xlib packages and `fonts-noto-cjk`.

The launcher starts only the pet. The brain window is hidden by default and can
be opened from the tray or with `--brain`. Start-at-login is off by default and
can be toggled from the tray or with `--autostart on|off|status`.

## Windows

Not built yet. See [`docs/WINDOWS.md`](../docs/WINDOWS.md) for the backend
work required before a PyInstaller `.exe` can be produced and tested.
