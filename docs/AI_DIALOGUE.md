# AI 台词：极小、自由、带性格的本地文字表达

NervePet 现在只使用 **llama.cpp**，只支持四个固定的、随主包内置的角色模型：

- **LoafLM-10M F32**（默认）
- **BeeLLM-Somnia 13M Q8_0**（托盘“AI 模型”切换，Apache-2.0）
- **DistilGPT2-82M**：`distilgpt2-finetuned-databricks` Q4_K_M（Databricks 微调版，用户指定模型，Apache-2.0）
- **Pythia-70M**：ONIX `pythia-70m-Q8_0`（用户指定模型，Apache-2.0）

不再支持 ONNX，不再支持用户导入模型，不再有模型管理器。主 `.deb` 同时携带四个 GGUF 和 `llama-server`，装完即可用。AI 只负责生成文字气泡，不写回 668 神经或身体状态；没有音频生成、语音合成或声音播放系统。

## 极小模型优先策略

不把通用聊天模型的参数规模当作升级目标。默认继续使用现有 10M/13M GGUF（约 41 MB / 15 MB）；用户指定的 DistilGPT2-82M（约 82 MB）与 Pythia-70M（约 73 MB）作为第三、第四个显式选项。四个模型都先通过提示词、采样、角色记忆和语气变化提升生命感。任何候选模型必须同时报告文件体积、峰值 RSS、首 token 延迟、生成速度、CPU 占用和实际中文/英文宠物语料表现。除非用户明确接受更大的安装包，否则不引入数百 MB 级模型作为默认依赖。

## 四个模型

| 模型 | 文件 | 许可 | 角色 |
|---|---:|---|---|
| LoafLM-10M F32 | 约 41 MB | `other`（项目所有者已确认使用） | 猫脑、短句、懒、怪、会跑题 |
| BeeLLM-Somnia 13M Q8_0 | 约 15 MB | Apache-2.0 | 蜜蜂、英文短句、胡话、`[mood]` 标签 |
| DistilGPT2-82M | 约 82 MB | Apache-2.0 | DistilGPT2 的 Databricks 微调版，作为用户指定第三模型 |
| Pythia-70M | 约 73 MB | Apache-2.0 | EleutherAI/pythia-70m 的 Q8_0 量化，通用基础模型 |

DistilGPT2-82M（Databricks 微调版）模型来源：[QuantFactory/distilgpt2-finetuned-databricks-GGUF](https://huggingface.co/QuantFactory/distilgpt2-finetuned-databricks-GGUF)，使用 Q4_K_M 量化。

兼容性：内部 profile/旧 key 仍为 `databricks`，菜单选择 key 为 `distilgpt2`；两者指向同一个 `distilgpt2-finetuned-databricks.Q4_K_M.gguf` 文件。

Pythia 模型来源：[pranil00/ONIX-pythia-70m-GGUF](https://huggingface.co/pranil00/ONIX-pythia-70m-GGUF)，使用 Q8_0 量化。

四者都由本机 `llama-server` 运行，只监听 `127.0.0.1` 的随机端口；模型 HTTP 请求仅在本机 loopback 进程间传输，不访问外网。LoafLM 使用 context 128，BeeLLM 使用 2048，DistilGPT2-82M 使用 1024，Pythia-70M 使用 2048。**同一时间只启用一个**；缺失/未加载完/正忙时回退中文台词库。模型服务通过后台线程和单请求队列运行，避免生成阻塞 GTK 主循环；服务退出时会被关闭。运行时的 HTTP 请求只发往本机 loopback，不连接云端。

## 使用

```sh
./run.sh                    # 默认 LoafLM，可托盘切 BeeLLM / DistilGPT2-82M / Pythia-70M
./run.sh --no-llm           # 强制只用内置中文台词库
./run.sh --llm-server PATH  # 开发时覆盖 llama-server
```

托盘“AI 台词”可运行时开关；“AI 模型”只在 LoafLM、BeeLLM、DistilGPT2-82M 与 Pythia-70M 之间切换。没有“管理模型”菜单，也不会扫描 `~/.local/share/nervepet/models` 的用户文件。

## 说话规则

模型的目标不是正确回答问题，而是像一只持续生活的小动物那样用短文字表达：可以答非所问、记错、犯傻、联想跳跃、编造梦境、表达偏见或说无厘头的话。不要把它训练/提示成客服或百科助手。短促、偶发、不完全可靠的表达是角色体验的一部分；身体事实仍来自实际事件，不能让模型虚构身体动作。


1. 75% 概率让当前模型自由回答随机短提示；不提供参考台词。
2. 25% 概率直接说 `LINES` 的固定中文台词。
3. 模型未加载、正忙、关闭时：100% 回退中文台词库。
4. 输出清理：去掉 role 前缀、`[mood]`、`<|...|>` 特殊标记、引号、think 标签、提示词回声；超过 90 字符、重复最近说过的话、同一句重复两遍就丢弃并重试（最多 3 次）。
5. 每次自由发言都附带极短的稳定内在提示（主导人格特征 + 当前情绪，例如 `temperament: curious; mood: uneasy`），只增加少量 token，避免 128-token Loaf 上下文被提示词占满。
6. Body note：最近 6 件身体事件，约 35% 请求附带最近 3 件作语境；不回写大脑。
7. AI 不驱动腿、翅膀、巨纤维，也不改变 `Fly.state`、LifeModel 或 profile；模型输出仅作为文字气泡。

## 采样

- 两个自由发言模型使用有边界的随机采样：`temperature=1.08`、`top_k=50`、`top_p=0.98`、`min_p=0.02`、`repeat_penalty=1.08`。
- 随机 seed，`max_tokens=40`，只在换行处停止；界面仍限制单条显示长度。
- 提示词刻意保持短小，混入古怪联想、错误意见、梦境和当前情绪/人格，鼓励偶尔跑题和胡话。
- LoafLM 用猫主题短提示，BeeLLM 用蜜蜂主题短提示，DistilGPT2-82M 与 Pythia-70M 用通用小型宠物短提示；`Body note` 只提供最近身体事件。
- 最近 8 条台词作为 avoid 列表。

## 隐私与非目标

- 没有音频生成、语音合成或声音播放；产品表达形式只有文字气泡和本地手账。
- 不做云端推理、对话上传、运行时模型下载或遥测。
- 不支持任意用户模型导入；托盘只切换四个固定模型。
- 小模型并不保证事实准确、语义稳定或每次输出都可读。错误、跑题和胡话是角色表达取舍，不应被当作可靠问答能力。
- 目前还没有可复现的目标机器 RSS、首 token 延迟、token/s 和语料质量报告；在这些指标完成前，不声称某个量化版本更优。

## 包与许可

主包 `nervepet_1.6.1+models_amd64.deb` 包含四个 GGUF、`llama-server` 和许可证/声明：

- LoafLM-10M：上游 `license: other`；完整包携带 `MODEL_NOTICE-LoafLM-10M.txt`。
- BeeLLM-Somnia：Apache-2.0。
- DistilGPT2-82M：Apache-2.0；完整包携带 `MODEL_NOTICE-DistilGPT2-82M.txt`。
- Pythia-70M：Apache-2.0；完整包携带 `MODEL_NOTICE-Pythia-70M.txt`。
- llama.cpp：MIT。
- 不再依赖 `onnxruntime`，不携带 ONNX 模型。
