# BMS Common Library 用户指南

## 1. 库概述

`BMSCommonLib` 是 FSEC BMS Simulink 工程的公共逻辑库，用于沉淀可复用、带 Mask、可测试并适合代码生成的基础模块。

当前版本包含：

- `Logic/DebounceOnDelay`
- `Logic/SR_Latch`

库文件：

```text
Reference/BMSCommonLib/BMSCommonLib.slx
```

## 2. 目录结构

```text
BMSCommonLib/
├─ BMSCommonLib.slx
├─ CreatLibScripts/
│  └─ slblocks.m
├─ Docs/
│  └─ BMSCommonLib_UserGuide.md
├─ Examples/
│  └─ BMSCommonLib_Demo.slx
└─ Tests/
   ├─ BMSCommonLib_Tests.mldatx
   ├─ BMSCommonLib_TestReport.md
   ├─ Inputs/
   │  ├─ DebounceOnDelay_Harness_Inputs.xlsx
   │  └─ SR_Latch_Harness_Inputs.xlsx
   └─ Coverage/
      ├─ DebounceOnDelay_Coverage.cvt
      ├─ DebounceOnDelay_Coverage.html
      ├─ SR_Latch_Coverage.cvt
      └─ SR_Latch_Coverage.html
```

## 3. 打开与使用

```matlab
open_system('BMSCommonLib');
```

打开 `Logic` 分类后，可将需要的库块拖入目标模型。

`CreatLibScripts/slblocks.m` 用于在 Simulink Library Browser 中注册个人库。需要将 `CreatLibScripts` 文件夹加入 MATLAB 工程路径，或者把 `slblocks.m` 移到 `BMSCommonLib` 根目录，然后执行一次：

```matlab
sl_refresh_customizations;
```

Library Browser 中的显示名称为 `BMS Common Library By Qmy`。

库块应保持库链接。不要直接修改模型实例的内部逻辑。需要修改时，应修改 `BMSCommonLib.slx` 中的库源块，重新运行库测试，再更新使用该库的模型。

## 4. DebounceOnDelay

### 4.1 功能

ON 延时确认防抖。`Condition` 必须持续满足配置的执行次数后，`DebounceFlag` 才置为 true。

该模块不是施密特双阈值 Hysteresis。

### 4.2 端口

| 端口 | 方向 | 类型 | 说明 |
|---|---|---|---|
| `Condition` | 输入 | `boolean` | 待确认条件 |
| `DebounceFlag` | 输出 | `boolean` | 确认后的布尔结果 |

### 4.3 Mask 参数

| 参数 | 默认值 | 类型 | 说明 |
|---|---:|---|---|
| `DurationTicks` | 5 | `uint16` | 需要累计的 Stateflow 执行周期数，范围 1 到 65535 |

### 4.4 当前时序行为

在固定步长 `0.1 s` 下进行库测试时，三个测试实例 `DurationTicks=4/5/6` 从输入条件变为 true 到输出首次为 true，实测分别为：

```text
DurationTicks=4  → 0.4 s
DurationTicks=5  → 0.5 s
DurationTicks=6  → 0.6 s
```

当前用单个 `Debounce` 状态实现计数和输出更新：每个执行周期执行 `during` 动作，`Condition` 为 true 时累计 `cnt`，达到 `DurationTicks` 的当周期将 `DebounceFlag` 置为 true。因此实际确认时间满足：

```text
实际确认时间 = DurationTicks × 控制周期
```

测试套件已将该时序固化为回归基线。

### 4.5 行为说明

- `Condition=false` 时输出复位为 false。
- 计数过程中 `Condition` 变为 false，计数清零。
- 确认后 `Condition` 变为 false，输出立即返回 false。
- `DurationTicks=1` 时，在第一个满足 `Condition=true` 的执行周期完成确认。

## 5. SR_Latch

### 5.1 功能

复位优先 SR 锁存器。

### 5.2 端口

| 端口 | 方向 | 类型 | 说明 |
|---|---|---|---|
| `Set` | 输入 | `boolean` | 置位 |
| `Reset` | 输入 | `boolean` | 复位 |
| `Value` | 输出 | `boolean` | 锁存状态 |

### 5.3 Mask 参数

| 参数 | 默认值 | 类型 | 说明 |
|---|---|---:|---|
| `InitQ` | false | `boolean` | 初始锁存值 |

### 5.4 真值表

| Set | Reset | Value |
|---|---|---|
| 0 | 0 | 保持 |
| 1 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 1 | 0 |

Set 与 Reset 同时为 true 时，Reset 优先。

`Value` 经单位延迟反馈，不形成代数环。

## 6. 示例模型

打开：

```matlab
open_system('BMSCommonLib_Demo');
```

示例模型包含：

- `DebounceOnDelay`：由阶跃输入演示延时确认，Scope 同时观察输入和输出。
- `SR_Latch`：Set 和 Reset 阶跃输入演示置位、复位和保持。

模型配置：

- 固定步长：`0.1 s`
- 仿真时间：`5 s`

## 7. Test Manager 测试

测试入口：

```text
Tests/BMSCommonLib_Tests.mldatx
```

测试使用两个保存在 `BMSCommonLib.slx` 内部的 Test Harness，不生成额外测试 `.slx`：

```text
DebounceOnDelay_Harness
SR_Latch_Harness
```

测试输入使用 Test Manager 的原生 **Inputs** 配置，保存在 `Tests/Inputs` 中：

- `DebounceOnDelay_Harness_Inputs.xlsx`：每个用例一个 Sheet，列为 `Time`、`Condition`。
- `SR_Latch_Harness_Inputs.xlsx`：每个用例一个 Sheet，列为 `Time`、`Reset`、`Set`。

每个测试用例直接引用对应工作簿的 Sheet 和范围；`PreloadCallback` 为空，`PostloadCallback` 只设置固定步长和 `DurationTicks` / `InitQ` 参数。

当前包含 16 个用例：

防抖套件（9 个用例）：

1. `Debounce_Duration4`
2. `Debounce_Duration5`
3. `Debounce_Duration6`
4. `Debounce_ShortPulse`
5. `Debounce_CountReset`：两段 4 周期脉冲被 1 个低周期打断后不累计，验证计数复位
6. `Debounce_Duration1_MinBoundary`：`DurationTicks=1` 最小边界
7. `Debounce_ClearAfterQualified`：已确认输出在 `Condition=false` 后立即清除
8. `Debounce_RetriggerAfterDrop`：条件中断后重新开始完整确认时间
9. `Debounce_IntermittentNoAccumulation`：间歇短脉冲不得累计触发

SR 锁存套件（7 个用例）：

1. `SR_Init0_SetHoldReset`
2. `SR_Init1_SetHoldReset`
3. `SR_ResetDominant`
4. `SR_Init1_HoldWithoutSet`：初始值为 1 且 Set/Reset 都为 0 时持续保持
5. `SR_OneTickSetPulse_Latches`：单周期 Set 脉冲锁存
6. `SR_OneTickResetPulse_Clears`：单周期 Reset 脉冲清零
7. `SR_MultipleSetResetCycles`：连续多轮 Set/Reset 的重复锁存与清除

执行方式：

```matlab
testFile = sltest.testmanager.TestFile(fullfile(currentProject().RootFolder, ...
    'Reference', 'BMSCommonLib', 'Tests', 'BMSCommonLib_Tests.mldatx'));
result = testFile.run;
```

## 8. 数据类型规范

库模块接口遵循以下约定：

- 布尔信号：`boolean`
- 周期计数：`uint16`
- 大于 65535 的计数：`uint32`
- 电压、温度、电流、阈值等物理量：优先 `single`
- 状态码、索引：使用整数类型

不要在库接口中依赖 `Inherit: auto` 作为唯一类型定义。新增库块时应显式设置输入、输出和参数类型。

## 9. 代码生成注意事项

- Mask 初始化中的 `double` 校验只运行在 MATLAB 主机端，不会直接生成到 MCU。
- `DurationTicks` 在进入 Mask Workspace 后被转换为 `uint16`。
- Constant 模块建议显式指定与 Mask 参数一致的数据类型。
- 生成代码后检查是否出现意外的 `double`、`float` 或整数转换。
- 使用 SIL 测试验证生成代码与模型行为一致。

## 10. 扩展库的步骤

新增库块时：

1. 在对应分类中创建 Subsystem。
2. 明确输入、输出、参数和数据类型。
3. 实现逻辑。
4. 创建 Mask。
5. 填写中文说明和帮助。
6. 在 Demo 模型中加入使用示例。
7. 在 Test Harness 中加入实例。
8. 在 Test Manager 中增加正常、边界、异常和复位测试。
9. 运行覆盖率并检查未覆盖分支。
10. 保存库，更新使用模型中的库链接。

## 11. 当前限制

- 暂未提供 OFF-delay 或双向防抖。
- 暂未提供 `.mltbx` 打包。
- SR_Latch 当前仅提供 `Value` 输出，未提供反相 `ValueBar` 输出。

