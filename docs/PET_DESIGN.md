# 神经小宠设计记录

这份文档记录“从果蝇到桌面宠物”这一层是怎么加的，以及哪些东西是真的、哪些是建模的、哪些只是好看的。

## 设计目标

1. **不背叛连接组。** 逃逸、转向、行走、理毛仍然必须由 `LIFSim` + `Fly` 产生。换皮、表情、手账、爱心都只能读状态，不能替它决定状态。
2. **一眼就想摸。** 内置咕咕与初代小飞，加一套可自由拼接的 2D 零件角色 DNA；圆润、有表情、会呼吸、会眨眼、会因状态改变姿态；所有状态都由 `Fly` 的真实字段驱动。
3. **让人舍不得关。** 本地持久化的亲密度、心情、成就、日记、跨天总结；摸摸有反馈，喂食有路径，泡泡可以追，手账能看到它“此刻的神经读数”。
4. **保持诚实。** 每个阶段的“真实 / 建模 / 表现”都要写清楚。任何“被吓到”的逃逸都必须能从 GF spike 追溯；高觉醒自发起飞是上游已有的阈值行为，保留原样。
5. **不增加运行负担。** 四个固定模型随主包；外观仍是 300×300 cairo 表面，主循环目标约 60 fps；不要求 GPU，不连接云端，不引入声音系统。

## 分层

| 层 | 文件 | 能改变什么 |
|---|---|---|
| 连接组 | `simcore/` | 668 神经元的放电。核心测试直接验证 |
| 身体 | `body/fly.py` | 由 `BrainSignals` 选择状态、步态、飞行、进食 |
| 灵魂 | `pet/soul.py` | 心情、亲密度、气泡、粒子、对事件的反应 |
| 手账 | `pet/profile.py` | 本地持久化的统计、成就、回忆 |
| 皮肤 | `render/pet_renderer.py` | 把 `Fly` 状态变成咕咕/小飞/零件角色画面 |
| 互动 | `app.py`、`platform/overlay.py` | 摸、拖、喂、玩、换装、手账 |

`PetSoul` 明确不导入 `Fly` 的任何私有状态来决定行为；它只读 `state / satiety / alt / heading / gait_phase` 并产生 UI 效果。互动层对模拟的唯一影响是**感觉增益**，不直接改神经元、不直接改 `Fly.state`（抱起时暂停 `Fly.update` 是唯一例外，松手立即恢复）。

## Pose：所有皮肤的公共输入

`render/pet_renderer.py` 里的 `Pose` 是每帧从 `Fly` + 可选 `PetSoul` 生成的只读快照：

| 字段 | 来源 | 画面上 |
|---|---|---|
| `legs` | `Fly.model.legs`（668 步态） | 四足零件的 4 条腿角度和抬落；小飞保留六腿渲染 |
| `walking / speed / phase` | `Fly` | 身体上下、倾斜 |
| `grooming` | `Fly.state` | 抬起前爪、舌头、闭眼 |
| `sleeping` | `Fly.state` | 身体压低、闭眼、鼻泡、Zzz |
| `feeding` | `Fly.state` | 张嘴、咀嚼、碎屑 |
| `flying / alt` | `Fly.state / alt` | 抬升、缩放、阴影变淡 |
| `heading` | `Fly` | 水平翻转（`cos(heading) < 0`） |
| `petted / happy / startled / sad` | `PetSoul` | 眼睛形状、腮红、张嘴、爱心/感叹号 |
| `carried` | `PetSoul` | 身体拉伸、腿悬空、摇晃 |
| `typing` | `TYPING` 推断 | 少量文字/粒子陪伴反馈；不播放声音 |

咕咕、初代小飞和零件角色都只消费这个 `Pose`。因此拼一个新角色不需要知道神经模拟，也不需要知道窗口系统。

## 神经读数与性格动画

渲染器仍然接收 `neural` 字典（保持接口稳定），但**不会把神经放电率直接映射成连续光环、身体抖动或任意动作**。身体运动仍由 Fly 状态机与步态决定。

当前待机动画会读取 LifeModel 的性格/情绪快照：好奇心轻微影响待机歪头，谨慎与压力影响极小的姿态偏移，玩耍倾向影响轻微弹动；呼吸信号用于清醒/睡眠时的微小身体缩放。这些效果只在非行走、飞行、理毛、进食、抱起或惊跳等状态应用，不会改变位置、heading 或 Fly.state。

神经读数保留在两个地方：

- **台词**：`_neural_line(neural)` 会把实时读数变成梗句；
- **手账**：实时显示 LC4、DNa、DNp09、DNg11、DNp02/04/11、全回路平均放电。

画面侧只保留一个瞬时特效：巨纤维放电时 `soul.startled` 触发约 0.4 秒的电环和电弧（`PetRenderer._draw_electric_ring`）。它不是持续光环，也不参与身体状态。

## 台词系统

台词表 `LINES` 位于 `pet/soul.py`：

- **30 组、207 条**主台词；另有 `SKIN_LINES` 给咕咕和初代小飞各 6 条身份梗。
- `_pick(group)` 在部分组里以 22% 概率混入当前皮肤的身份梗；同一组内不会连续说同一条。
- `_neural_line(neural)` 是动态神经台词：优先报 LC4（loom > 60/20）、DNa 左右差（>10）、DNp09（>10）、DNg11（>8）、DNp02/04/11（>8）、pop（>12 或 <3），温度 >1.15 时说“CPU 有点烫”等。
- 自动闲聊：初始 18–34 秒，之后 20–46 秒；只有气泡已结束、未被抱起、未睡着时才说。优先级：空闲 >1h → `longing`，>30min → `miss`，>10min → `lonely`（并冒汗），心情 <0.35 → `low`，>0.82 → `high`，深夜 → `late`，有神经数据时 45% 概率报实时放电率，否则按身体状态选 `idle`/`walking`/`flying`/`grooming`/`feeding`。
- 睡眠梦话：每 60–120 秒，在气泡空闲时说一句 `sleeping` 组；这样旧的 `sleeping` 组不再是死代码。
- 连续打字 `typing_level > 0.35` 超过 45 分钟后，气泡空闲时触发 `rest` 并清零计时；一起待满 1 小时触发一次 `together`。
- `pounced()` 在 `play` 和 `pounce` 两组之间随机选一组，旧的 `pounce` 组也不再闲置。
- 所有事件强制/非强制规则参见 `soul.py` 中 `talk()`：非强制台词在气泡剩余 >0.15s 时被忽略，强制台词可覆盖；同文本默认不重复。

## 数字生命层

`pet/life.py` 在身体和陪伴层之上增加一个明确建模的内部状态：

- 需求、情绪、人格分数、主导动机；
- 由真实互动、身体状态、空闲/打字/抱起状态缓慢推进；
- 重要事件写入带 metadata 的情景记忆，人格只做有上下限的微小变化；
- 只有主持久化宠物保存 `life_state`；额外临时宠物使用临时 life model；
- 长时间无互动且满足安全/精力门槛时，规划器可生成自主 play 或 explore 意图；两者都创建非食用泡泡，explore 会从四个屏幕边缘候选点中选择离历史探索记忆最远的位置；仍通过 `SugarField → DNa/DNp09` 驱动真实回路；
- 旧的 `Profile.mood` 是粗粒度显示/闲聊值，`life_state.emotions` 是更细的
  建模情绪；两者不互相冒充。

它不设置 `Fly.state`、不伪造 GF 放电。详细边界见
[`DIGITAL_LIFE.md`](DIGITAL_LIFE.md)。

## AI 台词（可选）

`pet/llm.py` 提供固定模型客户端：

- 模型：**随主包内置** LoafLM-10M（默认）、BeeLLM-Somnia 13M、DistilGPT2-82M 与 Pythia-70M；只通过托盘“AI 模型”切换，不接受导入或 ONNX。
- 运行时：内置 `llama-server`（llama.cpp）；模型一次只启用一个。
- 说话：75% 概率让当前模型自由回答随机短提示；不提供参考台词，英文/中文/胡话都接受。25% 概率直接说 `LINES` 里的固定中文台词；模型不可用/正忙时全部回退中文库。
- 反重复：每次随机 seed、高温度、`repeat_penalty`、最近 8 句 avoid 列表；输出清理 `[mood]` 标签、提示词回声、AI 自称、超长和重复句，最多重抽 3 次。
- Body note：`PetSoul` 记录最近 6 件身体事件（被摸、吃饼干、玩泡泡、巨纤维惊跳、被抱起/放下、睡着/醒来）；约 35% 的 AI 请求附带最近 3 件作为语境，只作提示，不作参考台词，也不回写大脑。
- AI 只决定措辞。它不写回 `Fly.state`、不改神经电流、不决定动作；身体始终由 668 神经元回路驱动。
- 异步单请求槽：生成在后台线程里，主循环仍以 60 fps 渲染；模型首字延迟不会卡住宠物。
- 托盘菜单“AI 台词”可运行时开关，“AI 模型”可切换 LoafLM / BeeLLM / DistilGPT2-82M / Pythia-70M；`--llm-server`、`--no-llm` 可在命令行指定。

## 咕咕、初代小飞与零件角色

- **水豚咕咕**：圆身体、小耳朵、大鼻子、头顶柚子；四足直接读取 668 步态。
- **初代小飞**：保留原始的 `FlyRenderer` 和六腿解析渲染。
- **自定义角色**：由身体 / 头 / 眼睛 / 四腿 / 尾巴 / 翅膀 / 花纹 / 配饰零件拼接；四足固定 4 个腿部槽位，由 `Pose.legs` 驱动。
- **初代小飞**：包裹原来的 `FlyRenderer`，保留 668 神经元的“原住民”，作为彩蛋。

四足动物现在使用同一套“连续头—颈—身体轮廓”骨架：耳朵、尾巴、四条腿、口鼻和花纹是围绕轮廓生长出来的；腿的角度和抬落直接读取 668 步态，不再由每套皮肤各自生成。

七种主形态不再是固定的三选一；`SKIN_ORDER` 是一个可扩展的皮肤注册表，新增动物只需要定义 `Skin` 和对应的渲染/点击区。

所有形象都由几何图元画出来。`tools/make_art.py` 用同一套渲染器生成 `docs/img/skins.png` 和 `docs/img/pets.gif`，因此图片不会和实现脱节。

### 点击区

宠物很小，但窗口是 300×300，且有大片透明区域用来放气泡。如果整块窗口都接收点击，会挡住桌面。所以：

- 每只宠一个 `Gtk.Window(POPUP)`，override-redirect，mapped 后重新应用 XShape；
- 输入区是一个**椭圆**，逐行近似成 XShape 矩形（`Overlay.set_input_ellipse`）；
- 透明区域用空输入区，点击直接穿透到下面的窗口；
- 拖动时 `Gdk.Seat.grab` 抓取指针，窗口及时跟随，松开释放；
- `TapSense` 的全局点击会被“点在宠物附近”抑制，否则摸它会被误判成敲桌面而触发逃逸。

## 互动流程

```
press on pet
  ├─ motion ≥ 7px → carry: soul.picked_up(), Fly.update paused, window follows pointer
  │                    release → soul.put_down(), state=IDLE, tiny squash
  └─ release (no drag) → soul.pet(): hearts, blush, bond +1.2, mood +0.06, memory/achievement
right click → Gtk.Menu (same actions as tray)
```

- 摸摸有 0.16 s 节流，避免连点刷爆亲密度；节流期间仍然给 2 颗爱心。
- 抱起来时 `Fly.update` 暂停，连接组仍在运行；松手后恢复。不会伪造“被抱起来时巨纤维放电”。
- 手里拿着它导致的光标接近不算威胁（`loom_gain=0`）。

## 小饼干与泡泡

`world/sugar.py` 的 `SugarDrop` 增加 `kind` 与 `edible`：

- `kind="treat"`：可食用；接触后 `Fly` 进入 `FEEDING`，饱腹度上升；这是建模的味觉/进食决定。
- `kind="toy"`：不可食用；但作为气味源进入同一个 `sugar_sense()`，因此转向和前进仍然注入真实的 DNa01/DNa02 与 DNp09。接触判定在 `app.py` 里转为“扑一下”的奖励，不进入 `FEEDING`。

这个设计让“陪它玩”与“喂它吃”共享同一套真实趋化通路，同时不污染测试：`behaviortest` 只构造 `treat`，`pettest` 明确验证 `toy` 不可被 `contact()` 返回。

## 手账数据

`Profile` 的 JSON 字段：

- 身份：`name`, `skin`, `created`, `last_seen`, `sessions`
- 关系：`bond`, `mood`
- 统计：`seconds`, `pettings`, `treats`, `plays`, `pounces`, `gf_spikes`
- 收集：`unlocked`, `memories`, `seen_skins`, `days`, `active_day`, `night_owl`

写入用 `tempfile.mkstemp` + `os.fsync` + `os.replace`，原子替换；读入时对缺失字段给默认值、对皮肤/成就做过滤。`roll_day()` 在跨天时把前一天写入一条回忆，例如：

```
12月16日 · 被摸了摸 5 次，吃了 2 块小饼干，追了 1 个泡泡，一起待了 20 分钟。
```

亲密度等级在 `pet/profile.py` 的 `LEVELS` 里；成就在 `ACHIEVEMENTS` 里。添加新成就只需要改这两个表与 `evaluate_achievements` 的条件。

## 手账窗口

`platform/journal.py` 是一个普通 GTK 窗口（不是 overlay）：

- 左上角是实时渲染的皮肤头像，随表情/动作更新；
- 当前亲密度等级、进度条；
- 换装按钮（即时切换主宠）；
- 陪伴时长、摸摸、小饼干、泡泡、GF 放电、见过的皮肤；
- “此刻的它”实时神经读数：loom、DNa L/R、DNp09、DNg11、DNp02/04/11、群体平均放电；
- 成就架与回忆列表。

窗口可滚动；关闭时隐藏而不销毁。应用内刷新频率约 4.5 Hz（`JOURNAL_EVERY = 0.22`），头像用当前渲染器现场画。

## 测试策略

- **连接组不变量**：沿用 `simtest` 与 `behaviortest`，不因皮肤而改。
- **宠物逻辑**：`pettest`（40 项）不依赖显示器和 GTK，覆盖持久化、跨天总结、成就幂等、无 profile 同伴、换装、玩具/小饼干区别、中文文本、两套内置皮肤渲染与状态动画、气泡位置、台词库完整性、睡梦话、LLM 回复过滤、body note、54 个零件变体、旧角色迁移、隐藏/恢复站、专属台词池，以及“高神经读数不产生连续画面变化、巨纤维放电会画短暂电环”的渲染检查。数字生命部分覆盖需求/情绪/人格演化、持久化、记忆 metadata、自主意图安全门控和连点节流。
- **视觉**：`tools/make_art.py` 是“图像回归”的人工前置；README 里看到的就是产品渲染器输出。
- **真人验收**：需要一台有 X11/XWayland 的 GNOME 桌面来确认窗口堆叠、输入形状、拖动与手账窗口。无头 CI 不覆盖这些；这是项目从上游继承的边界。

## 可扩展的方向

- 更多皮肤：只加 `Skin` 与 `_draw_*`。
- 更多玩具：让 `SugarDrop.kind` 多一种，或把玩具运动做成可插拔的 `PlayField`。
- 多宠互动：目前同伴共享同一套 `PetSoul` 逻辑但不持久化；可以让它们互相追泡泡。
- 文字表达：继续优化极小模型的提示词、记忆上下文和输出质量；产品范围保持纯文字，不增加音频或语音系统。
- 脑窗口：点击刺激已经存在，可以加“它此刻为什么这么做”的实时解释面板。
