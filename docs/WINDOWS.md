# Windows 版现状与移植清单

当前仓库能构建并验证的是 Ubuntu 包。Windows `.exe` **还没有构建**，原因不是缺一个打包命令，而是窗口层还没有移植。

## 已经跨平台的部分

- `nervepet/simcore/`：FlyWire 数据、LIF 模拟、信号转导（纯 Python + NumPy）。
- `nervepet/body/`：`Fly` 状态机（纯 Python + NumPy）。
- `nervepet/render/`：角色、脑图、小饼干/泡泡的 cairo 渲染（pycairo + NumPy + Pillow）。
- `nervepet/pet/`：皮肤、灵魂/手账、台词、好感与成就（纯 Python）。
- `nervepet/platform/autostart.py` 已包含 Windows 的 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 注册表实现。

## 仍然绑定 Linux 的部分

- `platform/overlay.py`：X11 override-redirect、XShape 输入区域、32 位 ARGB visual、鼠标抓取。
- `platform/taps.py`：XInput2 raw button 事件；全局点击/打字推断。
- `platform/environment.py`：EWMH 窗口台地、Mutter IdleMonitor、X11 坐标。
- `platform/gtkcompat.py`、`brain_window.py`、`journal.py`、`tray.py`：GTK 3 / GdkX11 / Ayatana AppIndicator。
- `platform/overlay.py` 的 `monitors()` / `pointer_position()` 直接查 X11。

Windows 需要的替代实现：

| 功能 | Linux 现状 | Windows 需要 |
|---|---|---|
| 透明置顶小宠窗口 | GtkWindow + override-redirect + ARGB visual | Win32 `WS_EX_LAYERED` + `UpdateLayeredWindow`，或等价的逐像素 alpha 窗口 |
| 点击穿透 / 椭圆命中 | XShape input region | `SetWindowRgn` 或扩展命中测试 |
| 拖动、右键菜单 | Gtk 鼠标事件 + 小菜单 | Win32 消息循环 + `TrackPopupMenu` |
| 系统托盘 | Ayatana AppIndicator | `Shell_NotifyIcon` + 原生菜单 |
| 鼠标/键盘空闲 | Mutter IdleMonitor | `GetLastInputInfo`，键盘用空闲回退推断 |
| 窗口台地 | EWMH `_NET_CLIENT_LIST` | `EnumWindows` + `GetWindowRect`（可选） |
| 脑窗口 | Gtk + BrainRenderer | Win32 窗口显示同一张 RGBA 帧，点击换算到 `nearest_neurons` |
| 手账 | GTK 控件 | Win32 控件，或先生成 HTML 并用浏览器打开（功能降级需确认） |
| 开机启动 | XDG autostart | 已实现：注册表 Run 键 |

## 构建与测试

建议用 Windows 原生环境或 GitHub Actions `windows-latest`：

1. 在 Windows 上安装 Python 3.11/3.12/3.13（当前代码最低 3.10）。
2. `pip install numpy pycairo Pillow`
3. 新增 `nervepet/app_windows.py` 和 `platform/win32*` 后端。
4. 用 PyInstaller 打包为 `--windowed --onefile nervepet.exe`。
5. 在真实 Windows 桌面上测试：置顶、透明、点击命中、拖动、托盘、右键菜单、多显示器、开机启动、退出清理。

在 Linux 上交叉编译 PyInstaller 不会生成可运行的 Windows 后端；即使只解决打包，X11/GTK 调用也会在 Windows 上直接失败。

## 打包限制

PyInstaller 的 bootloader 是平台相关的，不能从 Linux 直接“交叉打包”出 Windows exe；需要 Windows 构建机或 `windows-latest` runner。当前环境没有 Wine、MinGW、PyInstaller Windows 工具链，也没有 Windows 运行环境，因此本仓库没有放置一个无法验证的 `.exe`。

如果需要在当前仓库继续，建议先完成 Win32 窗口/托盘后端，再用 Windows CI 产出安装包。
