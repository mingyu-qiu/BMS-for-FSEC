# BMS_Core FaultManagement 测试与覆盖率报告

| 项目 | 结果 |
|---|---|
| 执行日期 | 2026-12-18 |
| 被测模型 | `BMS_Core/FaultManagement` |
| 测试框架 | 内置 `FaultManagement_Harness` |
| Test Manager 用例 | 26 |
| 通过 | 26 |
| 失败 | 0 |
| Decision Coverage | 383/396，96.7%；排除 13 个不可达目标后 100% |
| Condition Coverage | 400/400，100% |
| MC/DC Coverage | 124/124，100% |
| 需求实现链接 | 79 条，全部已解析 |
| 需求验证链接 | 138 条 Verify 链接 |
| 覆盖率报告 | `TestHarness/Coverage/BMS_Core_FaultManagement_Coverage.html` |

## 1. 测试结果

测试入口：

```matlab
testFile = sltest.testmanager.TestFile(fullfile(currentProject().RootFolder, ...
    "03_Firmware", "App", "Simulink", "TestHarness", "Tests", ...
    "BMS_Core_FaultManagementTests.mldatx"));
result = testFile.run;
```

最终结果：

```text
FaultManagement tests: 26/26 passed
Coverage: decision=383/396 (96.7% raw, 100% reachable),
          condition=400/400 (100%),
          MC/DC=124/124 (100%)
```

## 2. 本轮发现并修正的问题

测试发现 4 个防抖实例的 `DurationTicks` 仍被写死为 `10`，没有引用 `cal_FltDebounceTime`：

- `Deb_CellVoltDeltaL3`
- `Deb_CellTempDeltaL3`
- `Deb_BSUOffline`
- `Deb_HallOpen`

这导致 Delta 类 L3 确认时间变成 1.0 s，且 BSU 离线、霍尔断线防抖不随标定量变化。现已统一改为：

```text
max(round(cal_FltDebounceTime/t_Core),1)
```

修正后 Delta L3、BSU 离线、霍尔断线均在 `cal_FltDebounceTime=0.5 s` 时确认。

### 2.2 多级故障标志改用等级非零判定

原实现将 L1/L2/L3 的锁存结果通过 OR 生成故障标志。由于阈值嵌套，L2/L3 有效时 L1 必然有效，OR 中 L2/L3 输入无法独立控制输出，导致 19 个 MC/DC 结构性不可达目标。

现已在 10 个多级故障检测器中删除 `Log_*Flt` OR 模块及其专用 From 模块，改为：

```text
*Flt = (*AlmLevel != 0)
```

该修改使故障标志与最终告警等级保持一致，MC/DC 已从 87.6% 提升到 100%。

## 3. 未覆盖目标分析

### 3.1 Decision：13 个不可达目标

未覆盖的 13 个 Decision 均为永久锁存 L3 分支所用 `SR_Latch` 内部 Reset 开关的 true 分支：

- CellVoltHigh/Low L3
- CellTempHigh/Low L3
- 压差/温差 L3
- PackVoltHigh/Low L3
- PackSOCLow L3
- 充电/放电过流 L3
- BSU 离线、霍尔断线 L3

这些 L3 锁存器 Reset 输入固定连接 `false`，按需求只能下电重启清除，因此该分支不可达。

### 3.2 Condition 与 MC/DC

Condition 为 400/400，MC/DC 为 124/124，均达到 100%。原 OR 逻辑造成的 MC/DC 结构性不可达目标已通过等级非零判定消除。

## 4. 需求追溯

需求集：

```text
Requirement/Sets/BMS_Core_FaultManagement_Requirements.slreqx
```

- 需求总数：14
- `Implement` 链接：79 条，均解析到 `BMS_Core` 模型元素
- `Verify` 链接：138 条，覆盖全部 14 条需求
- 未解析链接：0

## 5. 产物

- 需求文档：`Requirement/Document/BMS_Core_FaultManagement_Requirements.md`
- 需求同步副本：`00_Project/Requirement/BMS_Core_FaultManagement_Requirements.md`
- 需求集：`Requirement/Sets/BMS_Core_FaultManagement_Requirements.slreqx`
- 模型实现链接：`Requirement/Links/BMS_Core~mdl.slmx`
- 测试计划：`TestHarness/Docs/BMS_Core_FaultManagement_TestPlan.md`
- 测试入口：`TestHarness/Tests/BMS_Core_FaultManagementTests.mldatx`
- 测试验证链接：`TestHarness/Tests/BMS_Core_FaultManagementTests~mldatx.slmx`
- 覆盖率过滤器：`TestHarness/Tests/BMS_Core_FaultManagement.cvf`
- Excel 输入：`TestHarness/Tests/Inputs/BMS_Core_FaultManagement_Harness_Inputs.xlsx`
- 合并覆盖率数据：`TestHarness/Coverage/BMS_Core_FaultManagement_Coverage.cvt`
- 覆盖率报告：`TestHarness/Coverage/BMS_Core_FaultManagement_Coverage.html`
- Test Manager PDF 报告：`TestHarness/Reports/BMS_Core_FaultManagement_TestReport.pdf`
- 覆盖率 PDF 报告：`TestHarness/Reports/BMS_Core_FaultManagement_Coverage_Report.pdf`
