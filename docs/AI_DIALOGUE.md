# AI 台词：固定内置的 LoafLM + BeeLLM

NervePet 现在只使用 **llama.cpp**，只支持两个固定的、随主包内置的角色模型：

- **LoafLM-10M F32**（默认）
- **BeeLLM-Somnia 13M Q8_0**（托盘“AI 模型”切换，Apache-2.0）

不再支持 ONNX，不再支持用户导入模型，不再有模型管理器。主 `.deb` 同时携带两个 GGUF 和 `llama-server`，装完即可用。AI 只负责“说”，不写回 668 神经或身体状态。

## 两个模型

| 模型 | 文件 | 许可 | 角色 |
|---|---:|---|---|
| LoafLM-10M F32 | 约 41 MB | `other`（项目所有者已确认使用） | 猫脑、短句、懒、怪、会跑题 |
| BeeLLM-Somnia 13M Q8_0 | 约 15 MB | Apache-2.0 | 蜜蜂、英文短句、胡话、`[mood]` 标签 |

两者都由本机 `llama-server` 运行，只监听 `127.0.0.1` 的随机端口。LoafLM 使用 context 128，BeeLLM 使用 2048。**同一时间只启用一个**；缺失/未加载完/正忙时回退中文台词库。

## 使用

```sh
./run.sh                    # 默认 LoafLM，可托盘切 BeeLLM
./run.sh --no-llm           # 强制只用内置中文台词库
./run.sh --llm-server PATH  # 开发时覆盖 llama-server
```

托盘“AI 台词”可运行时开关；“AI 模型”只在 LoafLM 与 BeeLLM 之间切换。没有“管理模型”菜单，也不会扫描 `~/.local/share/nervepet/models` 的用户文件。

## 说话规则

1. 75% 概率让当前模型自由回答随机短提示；不提供参考台词。
2. 25% 概率直接说 `LINES` 的固定中文台词。
3. 模型未加载、正忙、关闭时：100% 回退中文台词库。
4. 输出清理：去掉 role 前缀、`[mood]`、`<|...|>` 特殊标记、引号、think 标签、提示词回声；超过 90 字符、重复最近说过的话、同一句重复两遍就丢弃并重试（最多 3 次）。
5. Body note：最近 6 件身体事件，约 35% 请求附带最近 3 件作语境；不回写大脑。
6. AI 不驱动腿、翅膀、巨纤维，也不改变 `Fly.state`。

## 采样

- 两者共用自由说话路径：`temperature=0.9`、`top_k=40`、`top_p=0.95`、`min_p=0.05`、`repeat_penalty=1.2`。
- 随机 seed，`max_tokens=32`，遇到换行/句末停止。
- LoafLM 用猫主题短提示，BeeLLM 用蜜蜂主题短提示；`Body note` 只提供最近身体事件。
- 最近 8 条台词作为 avoid 列表。

## 包与许可

主包 `nervepet_1.2.2+models_amd64.deb` 包含两个 GGUF、`llama-server` 和许可证/声明：

- LoafLM-10M：上游 `license: other`；完整包携带 `MODEL_NOTICE-LoafLM-10M.txt`。
- BeeLLM-Somnia：Apache-2.0。
- llama.cpp：MIT。
- 不再依赖 `onnxruntime`，不携带 ONNX 模型。
