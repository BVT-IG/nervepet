# 工程熵与运行效率

## 指标

工程熵指数按可复现的方式计算：

```text
E = 10*dead_defs + 5*unused_imports + 8*long_functions
    + 0.25*max_function_lines + 0.5*max_cc + 100*duplicate_ratio
```

`simcore/` 与 `body/` 是连接组/身体 parity 层，保持冻结；`tests/` 不计入。
基线是 2026-12-17 清理前的 253.65。`tools/entropy_report.py` 可以直接复现。

## 当前结果

当前改版（固定双模型 + 零件外观 + 恢复站）测得：

- 工程熵指数：**46.58**
- 较优化前 253.65 下降 **81.6%**
- 死代码 0、未使用导入 0、长函数 2
- `pettest`：**26/26**
- 模拟/行为测试通过

这次改版删除了 ONNX、模型导入/管理器和六套旧皮肤，减少了一批复杂度；同时零件渲染器本身增加了新代码，所以熵值高于上一版的 26.51，但仍远低于 253.65 的基线。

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

`--pettest` 26 项覆盖手账、成就、摸摸/喂食/泡泡、台词库、GF 电环、两套内置皮肤、54 个零件变体、旧角色迁移、恢复站和专属台词池；它不依赖显示器或 GTK。
