# NervePet · 神经小宠

**一只由真实 668 神经元 FlyWire 连接组驱动的 Linux 桌面宠物。**

[English](README.md) | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/BVT-IG/nervepet/actions/workflows/tests.yml/badge.svg)](https://github.com/BVT-IG/nervepet/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Data: CC BY-NC 4.0](https://img.shields.io/badge/Data-CC%20BY--NC%204.0-lightgrey.svg)](DATA_LICENSE.md)

![NervePet：咕咕与初代小飞](docs/img/skins.png)

NervePet 是一个开源 Linux 桌面宠物。它不是循环播放的动画：程序以 1 kHz
运行一个真实的 668 神经元 LIF（漏电积分放电）子网络，这个子网络来自成年
黑腹果蝇（*Drosophila melanogaster*）的 FlyWire 全脑连接组；宠物的运动由这个
回路产生。另有一层陪伴系统，把放电率翻译成心情、台词和手账，但它不会伪造
逃逸或身体状态切换。

这是一个科学边界清楚、刻意保持小规模的模型：既可以当作桌面玩具，也可以当作
“真实连接组模拟如何接入交互应用”的可复现示例。

## 核心亮点

- **真回路，不是脚本。** 668 个神经元、18,968 条带符号的 FlyWire 突触，
  1 kHz 模拟。巨纤维（GF）逃逸通路由 LC4/LPLC2 逼近检测驱动，保留上游模型约
  4 ms 的首次放电延迟。
- **可以看见的科学。** 脑窗口显示 23,210 个重建胞体位置。点击任意区域会给
  最近的回路神经元注入电流；点巨纤维，宠物会通过真实通路逃逸。
- **本地、私密的 AI。** LoafLM-10M、BeeLLM-Somnia 13M、Databricks-82M 与 Pythia-70M 四个固定模型通过
  随包内置的 `llama-server` 运行。只有文字气泡与本地手账，没有音频生成、语音
  合成或声音播放；没有模型导入、没有 ONNX、没有遥测、没有账号，也不访问外网（模型请求仅走本机 localhost）。
- **会表达性格的外观。** 咕咕和初代小飞由 cairo 程序化绘制；眨眼、呼吸和待机时的轻微歪头/弹动会反映好奇心、谨慎、玩耍倾向和压力。自定义角色可拼接身体、头、眼睛、四腿、尾巴、翅膀、花纹和配饰。
- **自主意图，而非随机动作。** 动机规划器会综合需求、情绪与安全门槛，
  生成可解释、有限时长的自主意图；泡泡只是环境中的玩耍目标，追逐和转向仍由
  原有气味感知与 DNa/DNp09 神经通路决定。
- **会积累的陪伴与探索记忆。** 摸摸、投喂、追泡泡会改变心情和亲密度；自主探索成功后会记住到达的位置；自主目标超时未完成会轻微增加挫败感、无聊并降低信心。手账原子写入本地。
- **可解释的数字生命层。** 需求、情绪与人格会随身体状态、空闲时间和真实互动
  缓慢演化；主宠物的状态保存在 profile 中。长时间无互动且通过安全/精力门槛后，可能生成低风险的自主玩耍或探索目标；探索会避开已记录的位置，但移动仍由 668 神经元回路负责。
- **可复现的验证。** 两套源自上游的模拟/行为测试，加上 40 项无头宠物测试。

## 快速开始

环境要求：Ubuntu 24.04+（X11，或通过 XWayland 的 Wayland）、Python 3.10+、
GTK 3 及下列系统包。不需要 GPU。

```sh
sudo apt install python3-numpy python3-cairo python3-xlib python3-gi \
                 python3-pil gir1.2-ayatanaappindicator3-0.1 fonts-noto-cjk
```

从源码运行：

```sh
./run.sh
```

启动脚本会清理 snap 编辑器带来的 GTK 环境冲突；在 snap 打包的终端里请优先用
`./run.sh`，不要直接运行 `python3 -m nervepet`。完整环境与验证流程见
[CONTRIBUTING.md](CONTRIBUTING.md)。

发布构建产物可在
[Releases](https://github.com/BVT-IG/nervepet/releases) 页面获取。本地
构建唯一的 `.deb`（内含四个 GGUF 模型和 `llama-server`）：

```sh
./packaging/build_linux.sh
```

源码仓库有意不提交模型权重；发布包会携带，许可与声明见
[docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md)。

## 使用方式

| 操作 | 结果 |
|---|---|
| 左键点它 | 摸摸它，心情、亲密度和一句短反应。 |
| 按住拖动 | 把它抱起来，再放到别处。 |
| 右键点它 | 打开小菜单。 |
| Ctrl + 右键 | 在光标处放一块星星小饼干。 |
| 点小饼干 / 泡泡 | 移除它；宠物可能通过气味场找到它。 |
| 托盘 → 它的小脑袋 | 打开实时连接组窗口；点击可刺激。 |
| 托盘 → 小宠手账 | 打开本地手账和实时神经读数。 |
| 托盘 → 角色工坊 | 用零件拼自定义角色；管理恢复站。 |
| 托盘 → AI 模型 | 在 LoafLM-10M、BeeLLM-13M、Databricks-82M 与 Pythia-70M 之间切换。 |
| 托盘 → AI 台词 | 运行时开关本地 AI 发言。 |

常用参数：

```sh
./run.sh --no-llm          # 强制使用固定中文台词库
./run.sh --brain           # 启动时打开脑窗口
./run.sh --skin fly        # 以初代小飞启动
./run.sh --skin capybara   # 以咕咕启动
./run.sh --pettest         # 40 项无头陪伴测试
```

## 工作原理

```text
光标 / 时钟 / 空闲 / 气味
          │  感觉电流
          ▼
668 神经元 LIF 回路，1 kHz
          │  放电率、GF 放电
          ▼
Fly 状态机：走、理毛、吃、睡、飞
          │  姿态 + 状态
          ▼
PetRenderer（cairo）       PetSoul（心情、台词、手账）
```

科学核心位于 `nervepet/simcore/` 与 `nervepet/body/`；宠物层
（`nervepet/pet/`）和平台层（`nervepet/platform/`）叠在上面。脑窗口使用
FlyWire v783 的 23,210 个胞体位置；交互回路使用其中 668 个神经元。真实与
建模的分界测量见 [docs/PARITY.md](docs/PARITY.md)。

### 真实回路与建模边界

| 现象 | 真实连接组 | 建模 / 交互层 |
|---|---|---|
| 惊跳逃逸 | 巨纤维 → 逃逸运动神经元 | — |
| 逼近检测 | LC4/LPLC2 + 延迟抑制 | 光标运动 → loom 电流 |
| 左右转向 / 行走 | DNa01/DNa02、DNp09 | 气味与光标方位 → 感觉电流 |
| 理毛 | DNg11 | — |
| 睡眠 / 觉醒 | 回路基线与门控 | 空闲时间、时钟、刺激 |
| 小饼干接触 / 吃饭 | DNa/DNp09 负责接近 | 接触味觉与饱腹状态是建模的 |
| 泡泡追逐 | 同一套食欲转向通路 | 泡泡、奖励与玩耍状态是交互层 |
| 摸摸、爱心、聊天气泡 | — | 陪伴层；只影响心情/亲密度与感觉增益 |
| GF 电环 / 电弧 | 真实 GF 放电（约 0.4 s 视觉） | — |

模拟不会伪造 GF 放电或身体状态切换。交互层可以调节感觉增益（例如被摸或
被抱起时），但不能替回路决定“现在该逃”。

## AI 台词

台词层与身体有意分离：

- AI 只决定“说什么”，不决定身体做什么；它不是客服或百科，可以答非所问、记错、犯傻、做怪梦、说胡话，保留小动物式的不可靠和偶发性。
- AI 开启时，约 75% 是模型自由发言，25% 来自固定中文台词库；AI 关闭或
  不可用时，固定库兜底。
- 自定义角色可以写一组平坦的专属台词；这些台词会并入同一个固定台词池，
  与全局 200 多条台词一起等概率抽取，不会让共享台词失效。
- 发布包固定内置 LoafLM-10M（默认，`other` 许可，项目所有者已确认使用）、
  BeeLLM-Somnia 13M（Apache-2.0）、用户指定的 Databricks-82M
  （`distilgpt2-finetuned-databricks` Q4_K_M，Apache-2.0）与用户指定的
  Pythia-70M（ONIX `pythia-70m-Q8_0`，Apache-2.0），由 llama.cpp 在
  `127.0.0.1` 运行。
- 优先保持 10M/13M 的极小模型，不为追求答题能力换成数百 MB 的通用模型；通过短提示词、受控随机采样和当前人格/情绪来塑造文字表达；不生成或播放音频；每次生成都会附带极短的人格/情绪提示，保持文字表达的连续性。
- AI 不会写入模拟，不驱动腿或翅膀，也不触发 GF；没有任何遥测。

模型卡、采样、许可与隐私细节见 [docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md)。完整的数据流、内部状态、空间探索、记忆机制、文字表达和测试边界见 [docs/ARCHITECTURE.zh-CN.md](docs/ARCHITECTURE.zh-CN.md)。

## 数字生命

`nervepet/pet/life.py` 在主宠物之外维护一层明确建模的内部状态：

- **需求：** 饥饿、精力压力、好奇、舒适、社交、无聊、安全压力。
- **情绪：** 效价、唤醒、压力、好奇、依恋、自信、挫败；带惯性并限制在
  `[0, 1]`。
- **人格：** 好奇、社交、谨慎、活跃、坚持、爱玩；真实互动会带来很小的、
  有上下限的变化。
- **情景记忆：** 重要事件会把上下文、结果、重要度和状态快照写入现有
  profile JSON。
- **自主玩耍：** 长时间无互动且无聊/好奇较高时，可能生成一个静止、不可食用
  的泡泡。它只是环境中的 affordance；气味仍通过真实 DNa/DNp09 通路驱动，
  移动的最终决定权仍属于回路。

当前自动执行的意图只有玩耍和探索；吃、休息、社交等动机目前只显示评分，不会自动触发对应动作。数字生命层**不是**在声称 668 神经元回路里存在哺乳动物式情绪或意识。它不会
设置 `Fly.state`、伪造巨纤维放电或越过运动回路。旧的 `Profile.mood` 仍是
偏粗粒度的显示/闲聊值；`life_state.emotions` 是更细的建模情绪。主持久化宠物
保存 life state；额外临时宠物使用临时的 life model。细节与限制见
[docs/DIGITAL_LIFE.md](docs/DIGITAL_LIFE.md)。

## 详细技术文档

- [完整架构与数字生命说明](docs/ARCHITECTURE.zh-CN.md)：从连接组、身体控制、需求/情绪/人格，到自主意图、空间记忆、文字模型和验证方法。
- [数字生命层](docs/DIGITAL_LIFE.md)：内部状态、动机门槛、自主玩耍/探索闭环。
- [极小模型文字表达](docs/AI_DIALOGUE.md)：模型、采样、输出清理、隐私与许可。
- [角色与渲染设计](docs/PET_DESIGN.md)：Pose、角色零件、互动、手账与视觉边界。
- [测试 parity](docs/PARITY.md)：连接组/身体与宠物层的验证范围。
- [工程熵与运行效率](docs/REFACTOR.md)：复杂度指标和性能验证。
- [Windows 移植状态](docs/WINDOWS.md)：尚未实现的原生后端工作。

## 角色系统

内置角色为 **咕咕**（水豚）和 **初代小飞**（原始果蝇）。初代小飞锁定；咕咕
可以隐藏和恢复。

自定义角色由独立零件拼成：

- 身体：6 种
- 头：6 种
- 眼睛：8 种
- 腿：6 种（固定 4 个腿部槽位，由 668 步态驱动）
- 尾巴：7 种
- 翅膀：6 种
- 花纹：8 种
- 配饰：7 种

可爱、黑暗、抽象是**单个零件的属性**，不是整只角色的预设，可以自由混搭。
角色以 JSON 存在 `~/.local/share/nervepet/characters/`；删除的自定义角色进入
有容量上限的恢复站（12 个 / 8 MB）。数据模型与设计见
[docs/PET_DESIGN.md](docs/PET_DESIGN.md)。

## 测试与可复现性

```sh
./run.sh --simtest          # 6 项回路不变量
./run.sh --behaviortest     # 21 项模拟到身体的检查
./run.sh --pettest          # 40 项无头宠物检查
python3 tools/entropy_report.py --check --max 60
python3 tools/bench_runtime.py
```

模拟与身体测试默认固定种子（`DEFAULT_SEED = 20260821`），失败可复现。
`--pettest` 不需要显示器或 GTK，覆盖手账、成就、摸摸/喂食/玩耍、台词、零件
拼接、旧角色迁移、恢复站、专属台词池和“神经表现边界”。CI 在 Ubuntu 上运行
全部三套测试。工程熵指标与当前结果见 [docs/REFACTOR.md](docs/REFACTOR.md)。

## 科学范围与限制

NervePet **不是**全脑模拟、生物物理 Hodgkin–Huxley 模型或学习系统。范围有意
保持狭窄：

- 交互回路是 FlyWire v783 的 668 神经元子集；脑窗口的 23,210 个胞体是更大
  的解剖参考集。完整 FlyWire 连接组远大于此。
- 神经元是 1 kHz 的漏电积分放电单元，不是精细的区室模型；突触权重与形态
  都做了简化。
- 感觉转导、接触味觉、饱腹、玩耍奖励和宠物行为状态机都是围绕回路的建模。
- 两个台词模型非常小，输出常常随机或不合逻辑，这是设计的一部分；它们不是
  通用助手。
- 数字生命的需求、情绪、人格和情景记忆是在回路之上建模的；它们不是 668
  神经元的属性。
- 角色是原创程序化美术，灵感来自流行动物形象；不是官方素材，也与任何版权
  方无关联。
- Linux 桌面层使用 X11/XWayland 与 GTK。当前不支持 Windows；所需后端工作见
  [docs/WINDOWS.md](docs/WINDOWS.md)。

代码采用 MIT 许可。`upstream/data/` 下由 FlyWire 派生的数据采用
**CC BY-NC 4.0**，仅限非商业用途；见 [DATA_LICENSE.md](DATA_LICENSE.md)。
模型许可单独记录。

## 项目结构

```text
nervepet/
├── simcore/          # FlyWire 数据加载、LIF 模拟、信号构建
├── body/             # 果蝇状态机与步态模型
├── pet/              # 皮肤、零件、角色、手账、灵魂、数字生命、台词与 AI
├── render/           # cairo 宠物/脑/小饼干渲染器
├── platform/         # Linux overlay、GTK 窗口、托盘、桌面感知
├── world/            # 气味场、小饼干与泡泡
├── tests/            # simtest、behaviortest、pettest
├── app.py            # 运行时装配与主循环
└── cli.py            # 命令行入口
packaging/            # .deb 与启动器
docs/                 # 设计、parity、AI、Windows、重构记录
tools/                # 美术生成、基准、熵报告、检查工具
upstream/             # 未修改的 macOS 参考实现
```

## 数据、许可与引用

- **代码：** MIT，见 [LICENSE](LICENSE)。
- **FlyWire 派生数据：** CC BY-NC 4.0，见
  [DATA_LICENSE.md](DATA_LICENSE.md) 与 `upstream/data/`。
- **台词模型：** LoafLM-10M（`other`；项目所有者已确认使用）、
  BeeLLM-Somnia 13M（Apache-2.0）、Databricks-82M
  （`distilgpt2-finetuned-databricks` Q4_K_M，Apache-2.0）与 Pythia-70M
  （ONIX `pythia-70m-Q8_0`，Apache-2.0）；llama.cpp 为 MIT。细节与声明见
  [docs/AI_DIALOGUE.md](docs/AI_DIALOGUE.md)。

如果使用本工作，请引用 FlyWire 论文：

- Dorkenwald, S. et al. *Neuronal wiring diagram of an adult brain.*
  Nature 634, 124–138 (2024).
- Schlegel, P. et al. *Whole-brain annotation and multi-connectome cell
  typing of Drosophila.* Nature 634, 139–152 (2024).

macOS 参考项目是
[DenisSergeevitch/desktop-fly](https://github.com/DenisSergeevitch/desktop-fly)，
以未修改形式保留在 `upstream/`。Linux 移植在本仓库维护。NervePet 不是
FlyWire 或 Janelia 的官方项目。

## 参与贡献

欢迎开发者、神经科学研究者、设计师，以及所有希望桌面宠物更诚实的人参与。
提交 PR 前请先读 [CONTRIBUTING.md](CONTRIBUTING.md)。

适合的贡献包括：

- 新的模块化角色零件，或更清晰的零件渲染；
- 带聚焦回归测试的 bug 修复；
- 对“真实 vs 建模”边界的可复现改进；
- 可复现性或打包改进；
- 更易读的文档或翻译。

请不要修改 `upstream/`，它是 parity 基准。保持“表现层不得伪造神经事件”的
不变量。提交前运行三套测试和熵报告。

## 致谢

NervePet 建立在开放的 FlyWire 连接组数据，以及 Denis Shiryaev 的原始
DesktopFly 项目之上。也感谢每一个报告 bug、编写测试、绘制零件或改进说明
的人。项目在公开环境中维护，希望它可读、可测试，并对研究或单纯喜欢小生命
系统的人有用。

---

**一句话介绍：** 一只桌面宠物，它的逃逸、转向、行走和理毛由真实 668 神经元
连接组以 1 kHz 模拟产生，外面包着一层本地、尊重隐私的陪伴系统。
