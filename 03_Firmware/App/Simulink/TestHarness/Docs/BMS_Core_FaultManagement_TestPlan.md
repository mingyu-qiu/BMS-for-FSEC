# BMS_Core FaultManagement 测试计划

| 项目 | 内容 |
|---|---|
| 被测模型 | `Models/BMS_Core.slx` |
| 被测组件 | `BMS_Core/FaultManagement` |
| 测试框架 | 内置 `FaultManagement_Harness` |
| 需求集 | `Requirement/Sets/BMS_Core_FaultManagement_Requirements.slreqx` |
| 测试入口 | `TestHarness/Tests/BMS_Core_FaultManagementTests.mldatx` |
| 测试输入 | `TestHarness/Tests/Inputs/BMS_Core_FaultManagement_Harness_Inputs.xlsx` |
| 执行周期 | 0.1 s |
| 日期 | 2026-12-18 |

## 1. 测试框架

内置 Harness 对 FaultManagement 的三条虚拟总线输入进行解耦：

```text
10 个标量根输入
    ├─ BusCreator_BSU → Bus_BSUMeasurement
    ├─ BusCreator_IVT → Bus_IVTMeasurement
    └─ BusCreator_SOC → Bus_SOCEst
                         │
                   FaultManagement
                         │
              BusSelector_FaultManagement
                         │
               31 个标量根输出
```

数值输入经 `DataTypeConversion` 转为 `single`，三个数据有效性输入保持 `boolean`。31 个输出字段分别命名为 FaultManagement 输出总线元素名，便于 Test Manager 断言与 Data Inspector 查看。

测试输入统一保存在一个 Excel 工作簿中，每个测试用例对应一个 Sheet；测试用例通过 Test Manager 的 Inputs 映射到 Harness 根输入。

## 2. 测试用例

| 用例 | 关联需求 | 验证目的 |
|---|---|---|
| `FM_NoFault_Nominal` | FM-001、013、014 | 正常工作默认输出、31 个总线字段和降额系数 |
| `FM_HighGroup_AtThreshold_NoFault` | FM-002、003、005、006 | 高限故障等于阈值时不触发 |
| `FM_LowGroup_AtThreshold_NoFault` | FM-002、003、005、006、007 | 低限及过流边界等于阈值时不触发 |
| `FM_HighL1_EnterRecover` | FM-002、003、005、006、009、010、012 | 高限 L1 触发、回差保持、恢复与不降额 |
| `FM_HighL2_EnterRecover` | FM-002、003、005、006、009、010、012 | 高限 L2 触发、回差保持、恢复与双向降额 |
| `FM_HighL3_Latch` | FM-002、003、005、006、009、010、011、012 | 高限 L3、FatalFlt、永久锁存及 SOC 过高独立恢复 |
| `FM_LowL1_EnterRecover` | FM-002、003、005、006、009、010、012 | 低限 L1 触发、回差保持与恢复 |
| `FM_LowL2_EnterRecover` | FM-002、003、005、006、009、010、012 | 低限 L2 触发、回差保持、恢复与双向降额 |
| `FM_LowL3_Latch` | FM-002、003、005、006、009、010、011、012 | 低限 L3、FatalFlt 与永久锁存 |
| `FM_DeltaL1_EnterRecover` | FM-004、009、010、012 | 压差/温差 L1 触发、回差与恢复 |
| `FM_DeltaL2_EnterRecover` | FM-004、009、010、012 | 压差/温差 L2 触发、降额与恢复 |
| `FM_DeltaL3_Latch` | FM-004、009、010、011、012 | 压差/温差 L3 与永久锁存 |
| `FM_ChgCurrL3_Latch` | FM-007、009、010、011、012 | 持续充电过流仅 L3，FatalFlt 与锁存 |
| `FM_DischgCurrL3_Latch` | FM-007、009、010、011、012 | 持续放电过流仅 L3，FatalFlt 与锁存 |
| `FM_BSUOfflineL3_Latch` | FM-008、009、010、011、012 | BSU 离线三级故障及永久锁存 |
| `FM_HallOpenL3_Latch` | FM-008、009、011、012 | IVT 无效按三级处理及永久锁存 |
| `FM_SOC_HighL2_ChgDerateOnly` | FM-006、009、010、012 | SOC 过高 L2 只降低充电系数 |
| `FM_SOC_LowL2_DischgDerateOnly` | FM-006、009、010、012 | SOC 过低 L2 只降低放电系数 |
| `FM_CellTempHighL2Only` | FM-003、009、010、012 | 温度高 L2 单独作为电压温度类最大值 |
| `FM_CellTempLowL2Only` | FM-003、009、010、012 | 温度低 L2 单独作为电压温度类最大值 |
| `FM_CellTempDeltaL2Only` | FM-004、009、010、012 | 温差 L2 单独作为电压温度类最大值 |
| `FM_PackVoltHighL2Only` | FM-005、009、010、012 | Pack 过压 L2 单独作为最大值 |
| `FM_PackVoltLowL2Only` | FM-005、009、010、012 | Pack 欠压 L2 单独作为最大值 |
| `FM_SOCValidFalse_Gating` | FM-006、009、010、012、014 | SOC 无效时屏蔽 SOC 故障并覆盖恢复门控 |
| `FM_CellValidFalse_AllGates` | FM-001、002、003、004、008、009、010、011、012 | CellDataValid 无效时屏蔽电压/温度/压差/温差并覆盖高低恢复门控 |
| `FM_IVTValidFalse_AllGates` | FM-001、005、007、008、009、010、011、012 | IVTDataValid 无效时屏蔽过流/整包电压并覆盖恢复门控 |

## 3. 覆盖率要求

- Test Manager 测试文件开启 Coverage，指标为 Decision、Condition、MC/DC。
- Decision、Condition 和 MC/DC 的所有可控目标应达到 100%。
- L3 永久锁存器的 Reset 端固定为 false，其 `SR_Latch` 内部 Reset 开关的 true 分支不可达，应在报告中明确说明。
- 多级故障标志由 `AlmLevel != 0` 生成，不再保留三级锁存结果 OR，因此不存在由嵌套阈值导致的冗余 MC/DC 目标。

## 4. 通过准则

- 26 条 Test Manager 用例全部通过。
- 14 条需求均建立实现的 `Implement` 链接和验证的 `Verify` 链接。
- Condition 与 MC/DC 覆盖率达到 100%；除去 L3 Reset 结构性不可达目标后，Decision 达到 100%。
- HTML、CVT、PDF 报告全部成功生成。
