---
name: flowchart
description: 流程图产出能力(写 PRD 场景阶段 2 的子能力)。在方向稿环节,根据需求大小自动产出功能流程图和业务时序图(mermaid),帮助 PM 更好把控需求方向准确度。触发词:流程图、时序图、mermaid、画个流程。
---

# 流程图产出

## 输入
已通过 plan_check 的 writing_plan.json + 方向稿功能拆解(保证图与拆解一致)。

## 产出
`workspace/<案例名>/流程图.md`,含两段 mermaid:

### 1. 功能流程图(`flowchart TD`)
- 主流程 + 分支/异常路径
- 节点 ID 用英文小驼峰(如 `startOrder`),label 用中文
- 按端类型用 subgraph 分组:乘客端 / 服务端 / 司机端

示例:
```mermaid
flowchart TD
    subgraph passenger[乘客端]
        A[下单] --> B[填写起点终点]
    end
    subgraph server[服务端]
        C[计算预估价格] --> D{是否动态加价时段}
        D -- 是 --> E[应用加价系数]
        D -- 否 --> F[常规计价]
    end
```

### 2. 业务时序图(`sequenceDiagram`)
- 参与者:乘客 / 乘客端 / 代驾服务端 / 司机端 / 计费系统
- 成功路径 + 异常分支(如支付失败、司机取消)

示例:
```mermaid
sequenceDiagram
    participant P as 乘客
    participant C as 乘客端
    participant S as 代驾服务端
    P->>C: 发起代驾订单
    C->>S: 下单请求
    S-->>S: 动态加价计算
    S-->>C: 返回预估价
```

## 规则
- 输入严格来自已校验通过的产物,不自行补充功能
- 图的节点必须与方向稿功能拆解一一对应,不出现图外功能
