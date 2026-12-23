# 工程熵与运行效率

## 指标

工程熵指数按可复现的方式计算：

```text
E = 10*dead_defs + 5*unused_imports + 8*long_functions
    + 0.25*max_function_lines + 0.5*max_cc + 100*duplicate_ratio
```

`simcore/` 与 `body/` 是连接组/身体 parity 层，保持冻结；`tests/` 不计入。
基线是 2026-12-17 清理前的 253.65。`tools/entropy_report.py` 可以直接复现；CI 将工程熵预算固定为 **60.0**，超过即失败，避免后续功能堆积成复杂度回归。

## 当前结果

当前改版（固定双模型 + 零件外观 + 数字生命层）测得：

- 工程熵指数：**50.05**
- 较优化前 253.65 下降 **80.3%**
- 死代码 0（公开查询/兼容 API 单独列入白名单）、未使用导入 0、长函数 2
- `pettest`：**38 项无头检查**（含 6 小时确定性数字生命回放）
- 模拟/行为测试通过

数字生命层增加了新的内部状态和解释面，熵值因此高于上一版的 46.58；但互动复杂度换来了可解释的需求、情绪、人格和记忆，仍远低于 253.65 的基线。`concentration_at` 和 `attractant_vector` 保留为公开查询/测试等价性基准，融合感知路径不再在内部调用它们。

## 运行

- 训练/运行仍由 `simcore` 的 668 神经元、1 kHz LIF 驱动。
- 外观看板是 300×300 cairo 表面；`surface_to_pixbuf` 只转换 alpha 包围盒。
- 渲染、pixbuf、模拟的微基准：

```sh
python3 tools/bench_runtime.py
```

## 测试

```sh
./run.sh --simtest
./run.sh --behaviortest
./run.sh --pettest
```

`--pettest` 38 项覆盖手账、成就、摸摸/喂食/泡泡、台词库、GF 电环、两套内置皮肤、54 个零件变体、旧角色迁移、恢复站、专属台词池、数字生命、连点节流、自主意图和 6 小时状态稳定性回放、紧凑人格提示、空间新颖度探索；它不依赖显示器或 GTK。
