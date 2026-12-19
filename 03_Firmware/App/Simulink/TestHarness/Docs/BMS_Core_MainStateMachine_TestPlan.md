# BMS_Core 主状态机测试计划

| 项目 | 内容 |
|---|---|
| 被测模型 | `Models/BMS_Core.slx` |
| 被测组件 | `BMS_Core/Sf_BMSStateMachine` |
| 需求集 | `Requirement/Sets/BMS_Core_MainStateMachine_Requirements.slreqx` |
| 测试入口 | `TestHarness/Tests/BMS_Core_StateMachineTests.mldatx` |
| 执行周期 | 0.1 s |
| 初始参数 | `Reference/DataDictionary/BMS_DataDictionary.sldd` |
| 日期 | 2026-12-14 |

## 1. 测试框架

测试统一在 Simulink Test Manager 中维护和执行。测试文件包含 5 个测试套件、34 个测试用例，使用 `Simulink.SimulationData.Dataset` 注入根级输入，并使用自定义准则检查状态与输出。Test Manager 同时采集：

- Decision Coverage
- Condition Coverage
- MC/DC Coverage
- Stateflow 状态/子状态执行信息

每个测试用例执行独立的验证断言。测试文件与 Requirements Toolbox 中的 26 条需求建立 Verify 链接。完整运行后合并 `cvdata` 并生成 HTML 覆盖率报告：

```text
TestHarness/Coverage/BMS_Core_StateMachine_Coverage.html
```

## 2. 测试范围

### 初始化与 Standby

| ID | 测试用例 | 验证属性 |
|---|---|---|
| `TC01` | `Init_To_Standby_Safe` | 初始化后进入 Standby，输出安全默认值 |
| `TC02` | `Init_Before_First_Tick` | 第一个控制周期前保持 Init |
| `TC03` | `Run_Blocked_Without_HVReady` | 未建立高压时只请求闭合，不进入 Run |
| `TC04` | `Run_Entry_With_HVReady` | HVReady 后进入 Run，保持高压命令 |
| `TC05` | `Invalid_Request_Blocks_Operation` | 无效 VCU 请求禁止运行 |
| `TC06` | `Invalid_Request_With_HVNotReady` | 无 HVReady 且请求无效时保持安全断开 |

### Run 与模式切换

| ID | 测试用例 | 验证属性 |
|---|---|---|
| `TC07` | `Run_To_Standby` | Run 请求退出后返回 Standby |
| `TC08` | `Invalid_Request_Exits_Run` | 请求失效时退出 Run |
| `TC09` | `Run_To_Charge_Requires_HV_Reopen` | Run 不能直接切 Charge，需等待高压重开 |

### Charge 与充电控制

| ID | 测试用例 | 验证属性 |
|---|---|---|
| `TC10` | `Charge_Blocked_Without_HVReady` | 未建立高压时不进入 Charge |
| `TC11` | `Charge_Blocked_By_StartEnable` | 禁止充电请求不进入 Charge |
| `TC12` | `Charge_Blocked_By_StartEnable_NoHV` | 无允许位且无 HVReady 时保持安全输出 |
| `TC13` | `Charge_CC_Entry` | 进入 CC，电流为 10 A |
| `TC14` | `Charge_Init_To_CV` | 高单体电压时由 Charge_Init 进入 CV |
| `TC15` | `Charge_CV_Current_Ramp` | CV 电流按电压误差下降 |
| `TC16` | `Charge_Complete_Exit_To_Standby` | 充电截止置 ChgDone 并返回 Standby |
| `TC17` | `Charge_To_Run_Requires_HV_Reopen` | Charge 不能直接切 Run，需等待高压重开 |
| `TC18` | `Charge_To_Standby` | CC 子状态请求 Standby |
| `TC19` | `Charge_To_Standby_From_Init` | Charge_Init 子状态请求 Standby |
| `TC20` | `Charge_To_Standby_From_CV` | Charge_CV 子状态请求 Standby |
| `TC21` | `Invalid_Request_Exits_Charge` | 请求失效时退出 Charge |

### 故障与锁存

| ID | 测试用例 | 验证属性 |
|---|---|---|
| `TC22` | `Fatal_From_Standby_To_Error` | Standby 故障进入 Error |
| `TC23` | `Fatal_From_Run_To_Error` | Run 故障进入 Error |
| `TC24` | `HVLoss_From_Run_To_Error` | Run 中高压丢失进入 Error |
| `TC25` | `Fatal_From_Charge_To_Error` | Charge 故障进入 Error |
| `TC26` | `HVLoss_From_Charge_To_Error` | Charge 中高压丢失进入 Error |
| `TC27` | `Error_Latched_Without_Reset` | 故障消失后仍保持 Error |
| `TC28` | `Reset_Blocked_By_FatalFault` | ResetReq 不得清除仍然有效的故障 |
| `TC29` | `Reset_Blocked_By_Invalid_Sensor` | 传感器无效时 ResetReq 不得清除 Error |
| `TC30` | `Error_ResetReq_Ignored` | 运行期间 ResetReq 被忽略，Error 保持 |

### 边界与饱和

| ID | 测试用例 | 验证属性 |
|---|---|---|
| `TC31` | `Charge_CC_Current_Max_Clamp` | CC 电流上限饱和 |
| `TC32` | `Charge_CV_Lower_Clamp` | CV 电流下限钳位 |
| `TC33` | `Charge_CV_Current_Max_Clamp` | CV 电流上限钳位 |
| `TC34` | `Charge_Termination_Disabled_FactorZero` | 截止系数为 0 时禁止误截止 |

## 3. 覆盖率目标

| 指标 | 目标 |
|---|---|
| Decision | 100% |
| Condition | 100% |
| MC/DC | 100% |
| 场景执行 | 34/34 通过 |
| 状态与子状态执行 | 所有可达状态至少执行一次 |

Simulink Coverage 的生成代码 `Execution` 指标在 MIL Stateflow 模式下不适用；执行情况由测试通过率和 Stateflow 状态/子状态执行表核验。

## 4. 通过准则

- 所有 34 个场景的行为断言通过。
- Decision、Condition 和 MC/DC 达到 100%。
- 覆盖报告中不存在 `FFD0D0` 未覆盖标记。
- Stateflow lint、未连接端口和悬空线检查通过。
- 每轮模型修改后重新执行完整测试和覆盖率报告。
