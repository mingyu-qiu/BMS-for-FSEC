# BMSCommonLib 测试报告

## 1. 测试环境

- MATLAB/Simulink：R2024b
- 执行日期：2026-12-16
- 测试工具：Simulink Test Manager
- 测试框架：`BMSCommonLib.slx` 内部的 `DebounceOnDelay_Harness` 与 `SR_Latch_Harness`
- 测试文件：`Tests/BMSCommonLib_Tests.mldatx`
- 测试输入：`Tests/Inputs/DebounceOnDelay_Harness_Inputs.xlsx`、`Tests/Inputs/SR_Latch_Harness_Inputs.xlsx`
- 固定步长：`0.1 s`

## 2. 测试结果

| 项目 | 结果 |
|---|---:|
| 测试用例 | 16 |
| 通过 | 16 |
| 失败 | 0 |
| DebounceOnDelay | 9/9 通过 |
| SR_Latch | 7/7 通过 |

## 3. 测试用例

| 用例 | 验证内容 | 结果 |
|---|---|---|
| `Debounce_Duration4` | 4 周期防抖确认边界 | 通过 |
| `Debounce_Duration5` | 5 周期防抖确认边界 | 通过 |
| `Debounce_Duration6` | 6 周期防抖确认边界 | 通过 |
| `Debounce_ShortPulse` | 输入持续时间不足时不触发 | 通过 |
| `Debounce_CountReset` | 两段 4 周期脉冲被低电平打断后不累计，不触发 5 周期确认 | 通过 |
| `Debounce_Duration1_MinBoundary` | `DurationTicks=1` 最小边界与单周期确认 | 通过 |
| `Debounce_ClearAfterQualified` | 已确认输出在 `Condition=false` 后立即清除并保持 | 通过 |
| `Debounce_RetriggerAfterDrop` | 条件中断后计数归零，后续持续输入重新完成完整确认 | 通过 |
| `Debounce_IntermittentNoAccumulation` | 间歇短脉冲不累计，不会误触发 | 通过 |
| `SR_Init0_SetHoldReset` | `InitQ=0`、Set、保持和 Reset | 通过 |
| `SR_Init1_SetHoldReset` | `InitQ=1`、Set、保持和 Reset | 通过 |
| `SR_ResetDominant` | Set/Reset 同时为真时 Reset 优先 | 通过 |
| `SR_Init1_HoldWithoutSet` | `InitQ=1` 且 Set/Reset 都为假时持续保持为 1 | 通过 |
| `SR_OneTickSetPulse_Latches` | 单执行周期 Set 脉冲即可置位，并在脉冲结束后保持 | 通过 |
| `SR_OneTickResetPulse_Clears` | 单执行周期 Reset 脉冲即可清零，并在脉冲结束后保持 | 通过 |
| `SR_MultipleSetResetCycles` | 连续多轮 Set/Reset 的电平变化均可重复锁存与清除 | 通过 |

## 4. 覆盖率产物

- `Tests/Coverage/DebounceOnDelay_Coverage.cvt`
- `Tests/Coverage/DebounceOnDelay_Coverage.html`
- `Tests/Coverage/SR_Latch_Coverage.cvt`
- `Tests/Coverage/SR_Latch_Coverage.html`

## 5. 已解决时序问题

旧版防抖状态机使用 `Init → Count → Trigger` 三段状态，在固定步长 `0.1 s`、输入从 t=0 持续为 true 时，`DurationTicks=4/5/6` 的输出首次为 true 曾分别约为 0.7/0.8/0.9 s，比额定周期多约 3 个执行周期。

新版状态机在单个 `Debounce` 状态中完成计数和置位，实测时序如下：

```text
DurationTicks=4 → 0.4 s
DurationTicks=5 → 0.5 s
DurationTicks=6 → 0.6 s
```

测试期望已同步更新，防抖套件 5 个用例全部通过。

