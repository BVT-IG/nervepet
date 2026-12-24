# Packaging

## Linux

```sh
./packaging/build_linux.sh
```

Output:

- `dist/nervepet_1.6.0+models_amd64.deb` — 单一主包，内含 LoafLM-10M、
  BeeLLM-Somnia 13M、Databricks-82M、Pythia-70M、`llama-server` 和程序本体；没有模型导入/ONNX。

约 205 MB。包内模型位于 `/usr/share/nervepet/models/`，只读；软件不再扫描
用户模型目录。NO ONNX dependency, no `python3-onnxruntime` requirement.

The `.deb` is the standard Ubuntu package. It still needs the system
GTK/PyGObject/cairo/Pillow/Xlib packages and `fonts-noto-cjk`.

The launcher starts only the pet. The brain window is hidden by default and can
be opened from the tray or with `--brain`. Start-at-login is off by default and
can be toggled from the tray or with `--autostart on|off|status`.

## Windows

Not built yet. See [`docs/WINDOWS.md`](../docs/WINDOWS.md) for the backend
work required before a PyInstaller `.exe` can be produced and tested.
