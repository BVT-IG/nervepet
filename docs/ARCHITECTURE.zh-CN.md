# NervePet 技术架构与数字生命说明

> 本文是仓库当前实现的技术说明。它区分真实连接组计算、围绕连接组建立的交互模型，以及纯粹的视觉/文字表现。若本文与代码不一致，以代码和自动化测试为准，并应修正文档。

## 1. 项目目标与边界

NervePet 的目标不是做一个会回答问题的桌面聊天机器人，而是做一只**有持续内部状态、会记住经历、能形成有限自主意图，并且通过真实感知—运动回路行动的文字型桌面宠物**。

工程优先级：

1. **行为因果可信**：能行动时，优先让内部需求影响环境目标，再由感知和连接组产生动作；不直接写入运动结果。
2. **低熵、低资源**：优先复用现有回路和状态，避免堆叠大量规则、模型和后台服务。
3. **极小文字模型**：只负责表达，不负责控制；优先维持 LoafLM-10M / BeeLLM-Somnia 13M 的体积；用户指定的 DistilGPT2-82M 与 Pythia-70M 作为第三、第四选项。
4. **连续性**：状态、性格变化和重要经历在本地保存，跨会话可恢复。
5. **诚实可验证**：明确标注哪些来自 FlyWire、哪些是建模、哪些只是视觉或文字表现。

NervePet 当前是 Linux 桌面应用。它不是完整果蝇脑模拟，不是全脑生物物理模型，也不声称宠物具有意识或主观体验。

## 2. 系统分层

| 层 | 主要代码 | 输入 | 输出与职责 |
|---|---|---|---|
| 神经连接组 | `nervepet/simcore/` | 感觉电流、刺激 | 668 个 LIF 神经元的放电率与突触活动 |
| 身体控制 | `nervepet/body/` | 神经信号、时间、环境边界 | 行走、转向、理毛、进食、睡眠、飞行、逃逸等身体状态 |
| 世界与感觉 | `nervepet/world/`、`app.py` | 小饼干、泡泡、光标、窗口、时间 | 气味/趋化感觉、桌面目标、场景坐标 |
| 数字生命 | `nervepet/pet/life.py`、`motivation.py` | 身体状态、空闲/打字、饱腹、事件 | 需求、情绪、人格、动机分数、有限意图 |
| 陪伴与记忆 | `nervepet/pet/soul.py`、`profile.py` | 用户互动、GF 事件、生活状态 | 反应、文字气泡、亲密度、成就、情景记忆 |
| 文字表达 | `nervepet/pet/llm.py`、`soul.py` | 简短随机提示、性格/情绪线索、近期经历 | 本地小模型文字；不可用时固定中文台词兜底 |
| 视觉 | `nervepet/render/` | Fly 状态、Pose、PetSoul 状态 | Cairo 角色、气泡、粒子和短暂 GF 特效 |
| 桌面平台 | `nervepet/platform/`、`app.py` | X11/XWayland、GTK、鼠标和空闲信号 | 透明置顶窗口、点击穿透、拖动、托盘、手账 |

核心因果链：

```text
桌面/用户/环境
    │
    ├── 光标运动、空气刺激、时间、气味场
    │                 │
    │                 ▼
    │          感觉电流转导
    │                 │
    ▼                 ▼
生活状态观察     668-neuron LIF connectome (1 kHz)
    │                 │
    ▼                 ▼
需求/情绪/人格      神经放电率
    │                 │
    ▼                 ▼
有限自主意图       Fly 身体状态机
    │                 │
    └─生成环境目标    └─位置、姿态、动作
          │                 │
          └────气味感知─────┘
                            │
              结果观察 / 情景记忆 / 学习
                            │
                  文字表达与视觉表现
```

数字生命层可以创建或撤销一个环境 affordance（例如非食用泡泡），但它不能给身体下达“向左走 20 px”这样的运动命令。

## 3. 神经回路与身体控制

- 交互回路使用 FlyWire v783 的 668 个神经元子集和 18,968 条带符号突触。
- LIF 模拟以 1 kHz 步进。神经元模型、突触权重/延迟和形态均为简化模型，不是 Hodgkin–Huxley 区室模拟。
- LC4/LPLC2 相关逼近输入参与 loom 检测；巨纤维（GF）通路驱动真实逃逸反应。固定种子模拟检查中，突发 loom 后 GF 首次放电约 4 ms。
- DNa01/DNa02 与 DNp09 的活动参与转向/趋化；DNg11 相关信号参与理毛。
- 身体层 `Fly` 消费 `BrainSignals`，决定身体状态、步态、位置和运动。它不依赖 LLM 文本。

### 感觉输入边界

桌面光标、窗口台地、气味源、时间、温度/空闲等被转成感觉输入或状态观察。小饼干和玩具泡泡共享气味/趋化通路，但用途不同：

- `treat` 可食用；接触后身体进入建模的 feeding 流程，饱腹度增加。
- `toy` 不可食用；接触只产生扑击/玩耍结果，不会进入 feeding。
- 用户点击 GF 测试入口会对真实 GF 神经元群进行刺激；测试结果来自真实模拟的放电，不是播放预制逃逸动画。

### 真实与建模的分界

| 功能 | 连接组/身体真实计算 | 额外建模 |
|---|---|---|
| 逃逸 | GF 与下游身体反应 | 桌面光标/空气刺激的转导 |
| 行走、转向 | 神经驱动与 Fly 状态机 | 桌面目标和气味源 |
| 理毛、睡眠、飞行 | 身体状态机及其神经输入 | 时钟/空闲等环境调节 |
| 进食 | 身体 feeding 状态与运动 | 味觉、饱腹、奖励 |
| 需求、情绪、人格 | 不属于 668 神经元模型 | LifeModel 的交互层变量 |
| 自主探索 | 连接组负责趋化与运动 | 选择目标、泡泡 affordance、记忆学习 |
| 文字与表情 | 不属于连接组运动控制 | PetSoul、LLM、Pose/Cairo |

## 4. 数字生命状态

实现位置：`nervepet/pet/life.py`。

### 4.1 需求（Needs）

所有值限制在 `[0, 1]`：

- `hunger`：饥饿；随时间缓慢累积，feeding 和饱腹度会压低它。
- `energy`：精力压力；活动会增加压力，sleeping 会恢复。
- `curiosity`：好奇；长时间桌面空闲且宠物不在活动/睡眠状态时缓慢增加。
- `comfort`：舒适需求；被抱起时缓慢增加，放下后逐渐回落。
- `social`：社交需求；长时间无互动会累积，检测到持续打字时下降。
- `boredom`：无聊；长时间空闲时增加，活动/进食时下降。
- `safety`：安全压力；GF 惊跳事件会提高，之后缓慢衰减。

这些变量是工程上可解释的行为状态，不是对真实动物主观体验的测量。

### 4.2 情绪（Affect）

同样限制在 `[0, 1]`，包含：

- `valence`：正负效价；
- `arousal`：唤醒；
- `stress`：压力；
- `curiosity`：情绪层面的好奇；
- `attachment`：依恋；
- `confidence`：信心；
- `frustration`：挫败。

事件会产生小幅即时变化；常规更新通过带惯性的趋近函数逐渐接近目标值，避免某一帧或一次点击把整体状态瞬间改写。

### 4.3 人格（Personality）

包含 curiosity、sociability、caution、activity、persistence、playfulness 六个维度。初始值位于中间附近，学习值限制在 `[0.05, 0.95]`。真实事件只产生极小更新，例如一次摸摸使 sociability 增加 0.002；成功探索使 curiosity 增加 0.0012、persistence 增加 0.0005。负面结果可反向更新相关维度。

这是低速、有限的个体差异学习，不是梯度训练，也不是 LLM 微调。人格不会因为一次随机台词而改变。

### 4.4 动机评分

每次更新从需求和人格计算七类评分：

- eat ← hunger 与 persistence
- rest ← energy 与 caution
- explore ← curiosity 与 curiosity trait
- social ← social need 与 sociability
- play ← boredom 与 playfulness
- seek_comfort ← comfort 与 caution
- observe ← safety 的反向压力

最高分会写入 `last_motivation` / `last_reason`，供手账观察。**有评分不等于已经实现该类自主行为**：当前自动执行器只支持 play 和 explore；eat、rest、social、seek_comfort、observe 目前是可观察的动机，不会触发自动喂食、睡觉或社交行为。

## 5. 自主意图、玩耍与探索

实现位置：`nervepet/pet/motivation.py`、`nervepet/app.py`。

规划器是确定性的规则系统，不是 LLM Agent。它返回不可变的 `Intention`，字段包括 action、target、reason、score、confidence 和 duration。

### 5.1 安全门控

当前规划器要求：

- 桌面空闲至少 45 秒；
- 宠物未被抱起；
- 目标可用；
- 身体不能处于 sleeping、flying、feeding；
- safety 必须低于 0.72；
- energy pressure 必须低于 0.88。

未满足时返回 `None`。应用层另有冷却时间，避免意图连续生成。

### 5.2 当前两种意图

| 意图 | 触发条件 | 目标 | 最长计划时长 |
|---|---|---|---:|
| play | boredom ≥ 0.62 且 play score ≥ 0.34 | 附近的熟悉泡泡位置 | 18 s |
| explore | curiosity ≥ 0.78 且 boredom ≥ 0.48 | 远离已记录探索点的屏幕边缘候选位置 | 32 s |

意图的 duration 在应用层限制为 8–60 秒。当前 play / explore 均使用非食用泡泡作为气味 affordance。

### 5.3 空间新颖度选择

`select_novel_location()` 从四个屏幕边缘安全候选点中选择位置。已有探索记忆时，候选点得分为它到最近已记录探索位置的距离；选择该距离最大的点（maximin）。没有探索记忆时，使用宠物当前位置作为参照。坐标会再经过屏幕边界夹取。

这是一种很小的空间记忆启发式，不是地图、路径规划或地形理解。它不会知道窗口内部是什么，也不会识别屏幕上的真实物体。

### 5.4 结果闭环

- 宠物通过气味场感知泡泡，DNa/DNp09 等真实回路决定转向与移动。
- 成功碰到自主 explore 泡泡时，记录实际到达坐标、事件上下文、结果和当时需求/情绪/人格快照。
- 成功探索降低 curiosity / boredom，提升少量 valence / confidence，并更新 curiosity / persistence。
- 自主泡泡目标（play 或 explore）超时未完成时，目前共用 missed-play 反馈：轻微提高 boredom / frustration 并降低少量 confidence；该记忆事件暂时归入共享的 `play` 类型。
- 用户返回桌面或开始拖动/抱起时，自主泡泡被清除，不会把中断算成失败，也不会发放成功奖励。
- 用户手动移除自主泡泡不会给宠物成功玩耍奖励。

这是“需求 → 意图 → 环境目标 → 感觉 → 神经运动 → 结果 → 记忆/学习”的有限闭环。它不代表自由意志或意识。

## 6. 记忆与本地持久化

实现位置：`nervepet/pet/profile.py`、`soul.py`。

默认 profile 路径为：

```text
$XDG_STATE_HOME/nervepet/profile.json
~/.local/state/nervepet/profile.json  (XDG_STATE_HOME 未设置时)
```

也可用 `NERVEPET_PROFILE` 或 `NERVEPET_HOME` 指定位置。

profile 包含名字、皮肤、创建/访问时间、亲密度、粗粒度 mood、统计、成就、回忆、每日汇总和 `life_state`。写盘使用临时文件、fsync 和原子替换；读取时对缺失字段使用默认值，旧版本 profile 会通过默认字段迁移。

情景记忆包含文本、图标和受控 metadata，例如 kind、importance、context、outcome、position、learning_count，以及 needs/emotions/personality 快照。记忆最多保留 200 条。自主探索位置保存在 explore 记忆的 `metadata.position` 中，格式为桌面场景坐标字符串。

只有主持久化宠物的 life_state 被保存；额外临时宠物没有独立 profile，因此其 LifeModel 只在当前进程中存在。当前 AI 不是向量检索：它有概率读取最近一条 profile memory，并把短文本作为 prompt context。

`Profile.mood` 是早期陪伴系统使用的粗粒度显示/闲聊指标；`life_state.emotions` 是新加入的多维情绪模型。两者并行存在，不应混为同一数值。

## 7. 文字表达系统（无声音）

NervePet 是**纯文字表达**：文字气泡和本地手账，不生成音频、不合成语音、不播放声音。

实现位置：`nervepet/pet/llm.py`、`nervepet/pet/soul.py`。

### 7.1 固定极小模型

- LoafLM-10M F32：默认模型，约 41 MB。
- BeeLLM-Somnia 13M Q8_0：替代模型，约 15 MB，Apache-2.0。
- DistilGPT2-82M：`distilgpt2-finetuned-databricks` Q4_K_M，约 82 MB，Apache-2.0（用户指定）。
- Pythia-70M：ONIX `pythia-70m-Q8_0`，约 73 MB，Apache-2.0（用户指定）。
- llama.cpp 的 `llama-server` 在本机启动，监听随机端口的 `127.0.0.1`。
- 同一时刻只启动一个模型；LoafLM 默认上下文 128，BeeLLM 默认上下文 2048，DistilGPT2-82M 默认上下文 1024，Pythia-70M 默认上下文 2048。
- 模型缺失、服务启动失败、请求忙或输出不合格时，使用固定中文台词库。
- 运行时不连接云端、不上传对话、不发送遥测。localhost HTTP 仅用于本机进程之间的模型请求。

### 7.2 表达策略

模型不是客服或百科助手。提示词鼓励短句、奇怪联想、梦境、无伤害的错误意见、跑题和偶发胡话。模型可输出中文、英文或混合表达；不要求每次正确回答，也不要求每次都说话。

固定台词库与模型自由输出混合：模型启用时，约 75% 发言尝试自由模型生成，约 25% 直接从固定中文台词库选取；模型不可用时完全回退固定台词。随机提示不把固定台词作为示范答案。

每次自由发言附带很短的稳定人格/情绪提示；随机提示有时会带入最近身体事件、实时神经读数或最近一条记忆。最近经历只是上下文，不能授权模型编造身体动作。模型不能写入 LifeModel、profile、神经电流或 Fly 状态。

### 7.3 采样与保护

自由模型请求使用 temperature 1.08、top_k 50、top_p 0.98、min_p 0.02、repeat_penalty 1.08、max_tokens 40，并以换行停止。输出清理会去除角色前缀、特殊 token、mood 标签、提示词回声、AI 自我介绍和重复句；单条最多 90 字符。无效输出最多重试三次，再回退固定台词。

请求通过一个后台线程和单请求队列执行，避免模型生成阻塞 GTK/桌面主循环。模型服务在退出时被关闭。当前小模型并不保证稳定语义、事实准确或每次都能给出可读句子；这些随机性是体验取舍，不应被宣传为可靠推理。

## 8. 视觉与个体差异

`Pose` 每帧从 Fly 状态和 PetSoul / LifeModel 生成只读快照。渲染器只表现已有状态，不负责决定运动。

- walking / gait_phase：步态、身体起伏和倾斜；
- sleeping：闭眼、睡姿和呼吸缩放；
- flying / alt：升空、缩放和阴影变化；
- feeding / grooming：嘴部、爪部和相应动作；
- petted / happy / startled：表情、腮红、粒子和短暂反应；
- curiosity / caution / stress：只在非行走、飞行、理毛、进食、抱起或惊跳等状态时，微调待机倾斜；
- playfulness：微调待机时极轻的弹动；
- breath：驱动极小的身体缩放，睡眠时频率更慢。

神经放电率不会直接驱动持续光环、身体抖动或任意动作。GF 惊跳只在真实 GF 事件后显示短暂电环/电弧。视觉人格变化是外观表达，不是额外运动命令。

## 9. 运行效率与工程熵

- 连接组模拟仍是主要计算路径；不增加 GPU 依赖。
- 糖/气味感知复用单次稳定计算路径；粒子和糖滴列表原地压缩，避免每帧不必要分配。
- LIF 热循环中的不变系数被提升到循环外。
- 小模型只允许一个并发请求；模型生成在后台线程。
- `tools/entropy_report.py --check --max 60` 在 CI 中执行。当前文档记录的熵指数为 31.55，较 253.65 基线下降 87.6%；该指标只衡量部分代码结构特征，不代表生命感、性能或科学准确性。

## 10. 测试、复现与不覆盖项

本地验证：

```sh
./run.sh --simtest
./run.sh --behaviortest
./run.sh --pettest
python3 tools/entropy_report.py --check --max 60
python3 tools/bench_runtime.py
```

- `--simtest`：连接组关键不变量，包括静息 GF、loom 响应、行走驱动和刺激检查。
- `--behaviortest`：神经活动到身体行为的端到端检查。
- `--pettest`：40 项无头宠物测试，覆盖 profile、回忆、成就、陪伴、角色、台词、数字生命、长期确定性回放、空间探索和渲染边界。
- CI 还构建 Python wheel。

无头测试不等于完整桌面验收。窗口堆叠、透明输入区域、鼠标抓取、托盘、GTK 手账和真实 llama-server 模型加载仍需真实 Linux 桌面/模型文件验证。小模型的质量、RSS、首 token 延迟和 token/s 需要在目标机器实测，不能仅凭 GGUF 文件大小推断。

## 11. 当前未实现 / 不应误读

- 没有音频、语音合成或声音播放。
- 没有云端 AI、网络遥测或运行时模型下载。
- 没有任意模型导入或动态模型管理。
- 没有真实物体识别、屏幕语义理解、地形地图或通用路径规划。
- 没有自动喂食、自动睡觉、自动找人等尚未接入的动机行为。
- 没有多宠物独立持久化；额外宠物的 LifeModel 暂不跨会话保存。
- 没有 Windows 原生桌面后端或可验证的 Windows EXE。
- 没有意识、情感体验或完整生物脑的科学主张。

## 12. 后续演进原则

优先补齐可验证的连续性和生命闭环，而不是扩大模型：

1. 先对两个现有 GGUF 做可复现的体积、RSS、首 token 延迟、生成速度和角色语料质量基准；未经验证不替换默认模型。
2. 扩展记忆时优先复用现有 profile 与事件 metadata，明确遗忘/容量上限。
3. 每新增一种自主行为，必须有明确需求来源、门控、环境 affordance、真实感觉/运动路径、成功/失败结果和回归测试。
4. 新功能不能直接控制 Fly 的 heading、位置或 state 来伪造自主性。
5. 保持文字表达简短、低 token、低频率；允许安静、发呆和休息，不要求持续输出。
6. 所有行为都必须可解释、可关闭、可回归测试；不为“看起来活着”而堆砌复杂度。
