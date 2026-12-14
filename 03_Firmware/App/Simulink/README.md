# BMS_Core Simulink Model

本目录存放 BMS 应用层核心模型。

## Models/BMS_Core.slx

当前模型实现 `Sf_BMSStateMachine` 主状态机：

```text
Models/BMS_Core.slx
└─ Sf_BMSStateMachine
   ├─ Init
   ├─ Standby
   ├─ Run
   ├─ Charge
   │  ├─ Charge_Init
   │  ├─ Charge_CC
   │  ├─ Charge_CV
   │  └─ Charge_Complete
   └─ Error
```

预充不作为独立主状态。模型通过以下接口与独立接触器管理器协作：

- `HVCloseReq`：请求接触器管理器执行建压流程
- `HVOpenReq`：请求接触器管理器断开高压
- `HVReady`：接触器管理器反馈建压完成

`isHVReopenRequired` 确保 Run→Standby→Charge 或 Charge→Standby→Run 时，必须先观察高压断开并重新建压，不允许直接切换放电和充电模式。

## 输入

| 名称 | 类型 | 说明 |
|---|---|---|
| `VCUReq` | `uint8` | 0=Standby，1=Run，2=Charge |
| `VCUReqValid` | boolean | VCU 请求合法且未超时 |
| `SensorDataValid` | boolean | 应用测量数据有效 |
| `FatalFlt` | boolean | 任一阻止高压运行的故障 |
| `ResetReq` | boolean | 故障复位请求 |
| `HVReady` | boolean | 接触器管理器确认高压建立 |
| `ChgStartEnable` | boolean | 当前允许开始充电 |
| `CellVoltMax` | single | 最高单体电压 |

## 输出

| 名称 | 类型 | 说明 |
|---|---|---|
| `BMSState` | `uint8` | 0=Init，1=Standby，2=Run，3=Charge，4=Error |
| `HVCloseReq` | boolean | 请求建立高压 |
| `HVOpenReq` | boolean | 请求断开高压 |
| `ChgReqCurr` | single | 充电电流请求 |
| `ChgDone` | boolean | 充电完成脉冲/状态 |

## 参数初始化

工程打开时通过 `Scripts/startup_BMS_App_Simulink.m` 运行：

```text
Scripts/startup_BMS_App_Simulink.m
Scripts/BMS_Core_Params.m
```

模型自身的 `PreLoadFcn` 保持为空。参数初始化统一由工程启动脚本负责。

MATLAB 每次启动时由用户级 `startup.m` 调用 `Scripts/initialize_SATK.m`，
自动加载 Simulink Agentic Toolkit 并执行 `satk_initialize`。

当前参数均为占位值，待项目标定后替换，并迁移至 `BMS_DataDictionary.sldd`：

```text
cal_ChgCVVoltThd  = 4.1 V
cal_ChgCCCurr     = 10 A
cal_ChgCurrMax    = 20 A
cal_ChgCVGain     = 10 A/V
cal_ChgTermFactor = 10
cal_ChgTermTime   = 5 s
```

## 仿真

- 固定步长：0.1 s
- 核心执行周期：100 ms
- 状态机输入使用根级 Inport，便于通过 `Simulink.SimulationInput` 注入测试场景

已验证场景：

- Init→Standby
- Standby→Run
- Run→Standby→Charge 的强制重新建压
- Charge_CC→Charge_CV
- 充电截止后 `ChgDone`
- 故障→Error
- Reset→Standby

当前模型只实现主状态机，不包含接触器详细建压、故障监测、SOC 和保护算法子模型。

## 需求与验证

- 需求文档：`Requirement/Document/BMS_Core_MainStateMachine_Requirements.md`
- Requirements Toolbox 需求集：`Requirement/Sets/BMS_Core_MainStateMachine_Requirements.slreqx`
- 需求链接存储：`Requirement/Links/BMS_Core~mdl.slmx`
- 测试计划：`TestHarness/BMS_Core_MainStateMachine_TestPlan.md`
- 测试与覆盖率报告：`TestHarness/BMS_Core_StateMachine_TestReport.md`
- Test Manager 测试文件：`TestHarness/BMS_Core_StateMachineTests.mldatx`

执行测试：

```matlab
testFile = sltest.testmanager.TestFile(fullfile(currentProject().RootFolder, ...
    'TestHarness', 'BMS_Core_StateMachineTests.mldatx'));
result = testFile.run;
```
