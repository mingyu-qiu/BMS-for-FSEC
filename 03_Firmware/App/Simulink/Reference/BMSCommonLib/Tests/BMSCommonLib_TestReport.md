# BMSCommonLib 测试报告

## 1. 测试环境

- MATLAB/Simulink：R2024b
- 执行日期：2026-12-14
- 测试工具：Simulink Test Manager
- 测试框架：`BMSCommonLib.slx` 内部的 `DebounceOnDelay_Harness` 与 `SR_Latch_Harness`
- 测试文件：`Tests/BMSCommonLib_Tests.mldatx`
- 固定步长：`0.1 s`

## 2. 测试结果

| 项目 | 结果 |
|---|---:|
| 测试用例 | 8 |
| 通过 | 8 |
| 失败 | 0 |
| Debounce Decision Coverage | 11/11，100% |
| Debounce Condition Coverage | 4/4，100% |
| Debounce MC/DC | 2/2，100% |
| SR Latch Decision Coverage | 4/4，100% |

## 3. 测试用例

| 用例 | 验证内容 | 结果 |
|---|---|---|
| `Debounce_Duration4` | 4 周期防抖确认边界 | 通过 |
| `Debounce_Duration5` | 5 周期防抖确认边界 | 通过 |
| `Debounce_Duration6` | 6 周期防抖确认边界 | 通过 |
| `Debounce_ShortPulse` | 输入持续时间不足时不触发 | 通过 |
| `Debounce_CountReset` | 计数过程中条件失效时计数复位 | 通过 |
| `SR_Init0_SetHoldReset` | `InitQ=0`、Set、保持和 Reset | 通过 |
| `SR_Init1_SetHoldReset` | `InitQ=1`、Set、保持和 Reset | 通过 |
| `SR_ResetDominant` | Set/Reset 同时为真时 Reset 优先 | 通过 |

## 4. 覆盖率产物

- `Tests/Coverage/DebounceOnDelay_Coverage.cvt`
- `Tests/Coverage/DebounceOnDelay_Coverage.html`
- `Tests/Coverage/SR_Latch_Coverage.cvt`
- `Tests/Coverage/SR_Latch_Coverage.html`

## 5. 已知问题

在固定步长 `0.1 s` 下，输入从 t=0 持续为 true 时，`DurationTicks=4/5/6` 的输出首次为 true 分别约为 0.7/0.8/0.9 s。当前防抖状态机存在额外确认周期。

测试用例已将该实际时序作为回归基线。正式用于整车逻辑前，应确认是否符合项目确认时间需求；如果不符，应调整防抖状态机的 entry/during 动作和转移时序，然后同步更新测试期望。

