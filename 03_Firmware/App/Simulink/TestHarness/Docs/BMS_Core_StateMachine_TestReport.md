# BMS_Core 主状态机测试与覆盖率报告

| 项目 | 结果 |
|---|---|
| 执行日期 | 2026-12-10 |
| 被测模型 | `BMS_Core/Sf_BMSStateMachine` |
| Test Manager 测试用例 | 34 |
| 通过 | 34 |
| 失败 | 0 |
| Decision Coverage | 51/51，100% |
| Condition Coverage | 66/66，100% |
| MC/DC Coverage | 33/33，100% |
| 需求实现链接 | 26/26 |
| 需求验证链接 | 71 条 Verify 链接 |
| 需求验证状态 | 26/26 通过 |
| 覆盖率报告 | `TestHarness/Coverage/BMS_Core_StateMachine_Coverage.html` |

## 1. 本轮发现并修正的问题

### 1.1 Charge 完成或请求切换时无法退出

首轮测试发现 `ChgDone=true` 后主状态仍停留在 Charge。原因是布局重构时 `Charge → Standby` 直接转移丢失。

修正：

- 恢复 `Charge → Standby` 转移。
- 条件为 `VCUReqValid=false`、请求 Standby、请求 Run 或 `ChgDone=true`。
- 转移动作置位 `isHVReopenRequired`。

### 1.2 Standby 存在不可达分支

故障转移优先级高于 Run/Charge 正常迁移，因此 Standby 动作和正常迁移中的部分 `~FatalFlt` 判断不可达；`HVReady=true` 时，Run/Charge 迁移又会先于 Standby during 动作执行。

修正：

- 删除 Standby during 内被状态迁移完全遮蔽的请求分支。
- 删除 Standby→Run、Standby→Charge 和 Standby during 中冗余的 `FatalFlt` 条件。
- 故障行为仍由优先级更高的 Error 转移保证。

### 1.3 Charge_Init 启动周期过短

`Charge_Init` 原先在进入当拍就迁往 CC/CV，导致父状态无法从 Init 子状态安全退出，也没有明确的 100 ms 充电初始化周期。

修正：

- 增加局部变量 `isChgInitDone`。
- Charge 入口清零。
- `Charge_Init` during 动作在第一个控制周期置位。
- 下一周期再进入 CC 或 CV。

### 1.4 Init 到 Standby 的时间条件

原 `[after(1,tick)]` 的 False 结果在首个调度周期不可观测。改用单条无条件 Init 出边，Stateflow 第一次调度时进入 Standby，保持相同的 100 ms 初始化语义并消除不可达判定。

### 1.5 Charge_Init 到 CV 的判断短路

低电压时 CC 分支优先执行，原 `[CellVoltMax >= threshold]` 的 False 结果无法求值。

修正：

- CC 分支使用 `[isChgInitDone && CellVoltMax < cal_ChgCVVoltThd]`。
- CV 分支使用 `[isChgInitDone]` 作为同源兜底。

## 2. 测试结果

完整测试入口为 Simulink Test Manager 测试文件：

```matlab
testFile = sltest.testmanager.TestFile(fullfile(currentProject.RootFolder, ...
    "TestHarness", "Tests", "BMS_Core_StateMachineTests.mldatx"));
result = testFile.run;
```

最终结果：

```text
BMS_Core main-state-machine tests: 34/34 passed
Coverage: decision=51/51 (100.0%),
          condition=66/66 (100.0%),
          MC/DC=33/33 (100.0%),
          execution=N/A
```

## 3. Execution Coverage 说明

解释型 Stateflow 模型在 MIL 覆盖率报告中没有生成代码 `Execution` 指标，因此 Simulink 报告显示 `NA`。本轮以以下数据替代核验执行完整性：

- 34 个 Test Manager 测试用例全部执行完成并通过。
- 顶层 `Init`、`Standby`、`Run`、`Charge`、`Error` 均被执行。
- 充电子状态 `Charge_Init`、`Charge_CC`、`Charge_CV`、`Charge_Complete` 均被执行。
- 覆盖率 HTML 中不存在 `FFD0D0` 未覆盖标记。

如需生成代码级 Statement/Execution Coverage，应增加 Embedded Coder 代码生成和 SIL 测试，该工作不属于本轮 MIL Stateflow 单元测试范围。

## 4. 产物

- 需求文档：`Requirement/Document/BMS_Core_MainStateMachine_Requirements.md`
- 需求集：`Requirement/Sets/BMS_Core_MainStateMachine_Requirements.slreqx`
- 测试计划：`TestHarness/Docs/BMS_Core_MainStateMachine_TestPlan.md`
- 测试入口：`TestHarness/Tests/BMS_Core_StateMachineTests.mldatx`
- 测试需求链接集：`TestHarness/Tests/BMS_Core_StateMachineTests~mldatx.slmx`
- 合并覆盖率数据：`TestHarness/Coverage/BMS_Core_StateMachine_Coverage.cvt`
- 覆盖率报告：`TestHarness/Coverage/BMS_Core_StateMachine_Coverage.html`
- Test Manager 报告：`TestHarness/Reports/BMS_Core_StateMachine_TestReport.pdf`
- 覆盖率报告：`TestHarness/Reports/BMS_Core_StateMachine_Coverage_Report.pdf`
