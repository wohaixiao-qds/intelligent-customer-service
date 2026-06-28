# 基于 Harness Engineering 的 LLM 意图识别约束与恢复方案
# Harness-Driven Constraint and Recovery Plan for LLM Routing

## 1. 文档信息 / Document Info

- 文档名称：基于 Harness Engineering 的 LLM 意图识别约束与恢复方案
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-26
- 适用范围：当前仓库 `intelligent-customer-service`
- 关联文档：
  - [ecommerce-agent-harness-design.md](ecommerce-agent-harness-design.md)
  - [after-sales/README.md](../after-sales/README.md)

## 2. 背景问题 / Problem Statement

当前项目的意图识别主链路，仍然以规则与 `if / elif` 业务分支为主，LLM 只在部分场景中承担补充修正职责。

这种方式在售后首批场景中可以工作，但随着电商客服域持续扩展，会出现以下问题：

- 新增场景需要继续堆叠业务识别规则
- 规则之间会出现覆盖顺序与优先级冲突
- 业务知识沉淀在代码里，不利于 prompt、样例和评测联动演进
- 路由修复主要依赖改代码，而不是改 prompt 和补 eval
- 难以形成真正的 `harness-first` 迭代闭环

因此，本方案的目标不是“彻底去掉一切确定性逻辑”，而是：

- 去掉识别型业务规则
- 保留 harness 化的系统约束
- 让 LLM + Prompt 成为意图识别主判器
- 让 harness 负责约束、恢复、回归和验收

## 3. 核心结论 / Key Conclusions

### 3.1 不再让规则承担主识别职责 / Rules Should Not Be the Primary Classifier

后续若继续保留大量如下逻辑：

- `if 命中投诉词 -> complaint_escalation`
- `if 命中退货词 -> after_sales_apply`
- `if 命中维修进度词 -> after_sales_progress`

本质上仍是在手写场景分类器。

这类规则会随着：

- 场景数量增长
- 话术数量增长
- 多轮上下文复杂度增长

而持续膨胀。

### 3.2 约束必须保留，但要升级为 Harness Contract / Constraints Must Stay as Harness Contracts

项目中仍然需要确定性机制，但它们应以以下形式存在：

- schema 校验
- 允许输出集合
- 低置信度阈值
- 高风险强制转人工
- 输出冲突检测
- 超时与脏输出恢复链路

这类逻辑不再负责“理解用户在说什么”，只负责“系统不能乱做什么”。

### 3.3 新方向：识别靠 LLM，约束靠 Harness，恢复靠 Recovery Ladder / New Direction

目标运行原则应为：

- 识别靠 `LLM + Prompt`
- 专业化靠 `skill`
- 约束靠 `harness policy`
- 恢复靠 `fallback / retry / clarify / handoff`
- 稳定性靠 `eval harness`

## 4. 目标设计 / Target Design

### 4.1 总体链路 / End-to-End Flow

```mermaid
flowchart LR
    A["用户问题"] --> B["Context Builder"]
    B --> C["LLM Router"]
    C --> D["Harness Policy Validator"]
    D --> E["Skill Router"]
    E --> F["Decision / Tool / Retrieval"]
    F --> G["Response / Guardrail"]
    G --> H["Trace"]
    H --> I["Harness Eval / Replay / Judge"]
```

### 4.2 分层职责 / Layer Responsibilities

| 层 | 主要职责 | 不负责什么 |
| --- | --- | --- |
| `Prompt` | 解释用户诉求、区分 domain 和 scenario | 不做系统风控 |
| `LLM Router` | 输出结构化意图结果 | 不直接做最终放行 |
| `Harness Policy` | 做 schema、边界、阈值、风险约束 | 不做业务语义理解 |
| `Skill Router` | 按 scenario 进入专业 skill | 不重新分类用户问题 |
| `Recovery Ladder` | 处理超时、脏输出、低置信度、多意图 | 不承担正常识别主流程 |
| `Eval Harness` | 做回归与比较 | 不参与线上主执行 |

## 5. 旧规则与新约束的边界 / Boundary Between Old Rules and New Constraints

### 5.1 应退出主链路的内容 / What Should Leave the Main Routing Path

以下内容不应再以 `if / else` 形式继续扩张：

- 售后申请识别
- 售后进度识别
- 售后流程问答识别
- 售后规则问答识别
- 投诉升级识别
- 订单、退款、物流等普通业务域的自然语言分类

这些属于业务语义判断，应该交给：

- prompt 场景定义
- few-shot 示例
- 反例约束
- LLM 输出

### 5.2 应保留并升级的约束 / What Should Stay as System Constraints

以下内容应保留，但转成 harness policy：

- `intent` / `scenario` 输出必须落在白名单中
- `scenario` 与 `skill` 必须存在合法映射
- 低置信度不能继续进入高执行风险动作
- 高风险场景必须允许 `clarify` 或 `handoff`
- 多意图问题不能直接强判为单一路由
- 输出 JSON 不合法时必须进入恢复链路
- LLM 超时不可直接影响最终用户体验

## 6. Harness Policy 设计 / Harness Policy Design

### 6.1 Policy 的定位 / Role of Policy

`policy` 不再是“识别规则表”，而是“路由治理契约”。

建议从当前的 `rules.py` 逐步迁移为以下结构：

- `router_schema_policy`
- `router_confidence_policy`
- `router_risk_policy`
- `router_recovery_policy`
- `skill_binding_policy`

### 6.2 Policy 约束清单 / Policy Constraint Checklist

建议首批至少包含以下约束：

1. `allowed_intents`
2. `allowed_scenarios`
3. `allowed_domain_to_scenarios`
4. `scenario_to_skill_map`
5. `min_confidence_for_direct_route`
6. `min_confidence_for_tool_action`
7. `high_risk_scenarios`
8. `force_clarify_conditions`
9. `force_handoff_conditions`
10. `llm_parse_failure_recovery`
11. `llm_timeout_recovery`
12. `multi_intent_recovery`

### 6.3 售后域首批策略 / First Policy Set for After-Sales

售后域建议先落以下约束：

- 允许场景：
  - `after_sales_apply`
  - `after_sales_progress`
  - `complaint_escalation`
  - `sop_qa`
  - `policy_qa`
- 高风险场景：
  - `complaint_escalation`
- 低置信度阈值：
  - `confidence < 0.65` 默认澄清
- 高执行风险阈值：
  - `after_sales_apply` 若低于 `0.75` 不允许直接进入强动作决策
- 输出冲突：
  - 若 `scenario=after_sales_apply` 但无售后相关语义证据，则退回澄清

## 7. Recovery Ladder 设计 / Recovery Ladder Design

### 7.1 为什么需要恢复梯子 / Why a Recovery Ladder is Needed

如果去掉业务识别规则，系统必须具备标准恢复能力，否则一次 LLM 波动就会直接把路由质量打穿。

因此，恢复能力必须显式建模，而不能靠临时分支补丁。

### 7.2 标准恢复顺序 / Standard Recovery Order

建议统一恢复顺序如下：

1. `retry_same_prompt`
2. `retry_compact_prompt`
3. `retry_domain_router`
4. `clarify_with_user`
5. `safe_fallback_answer`
6. `handoff`

### 7.3 各类异常对应恢复动作 / Recovery by Failure Type

| 失败类型 | 首选恢复动作 | 次级动作 |
| --- | --- | --- |
| LLM 超时 | `retry_compact_prompt` | `clarify_with_user` |
| JSON 解析失败 | `retry_same_prompt` | `retry_compact_prompt` |
| 输出字段非法 | `retry_same_prompt` | `clarify_with_user` |
| 置信度过低 | `clarify_with_user` | `safe_fallback_answer` |
| 多意图冲突 | `clarify_with_user` | `handoff` |
| 高风险命中 | `handoff` | `clarify_with_user` |
| 路由与上下文冲突 | `retry_domain_router` | `clarify_with_user` |

### 7.4 售后首批恢复语义 / First Recovery Semantics for After-Sales

售后域建议明确这几个恢复分支：

- 申请 / 进度 / 规则 / 流程分不清时：
  - 先澄清用户是“要申请”、“问进度”还是“问规则”
- 投诉与普通规则咨询混淆时：
  - 默认抬高风险等级，必要时直接走人工
- 仅识别到售后域但无法识别子场景时：
  - 不要硬判，直接进入售后域内澄清

## 8. Prompt 设计原则 / Prompt Design Principles

### 8.1 Prompt 不再依赖规则结论 / Prompts Should Not Depend on Rule Outputs

当前 router prompt 仍然带有：

- `current_intent`
- `current_scenario`
- `current_category_hint`

在 LLM 主判模式下，这些不应继续作为强依赖前提。

建议改为：

- `candidate_domains`
- `candidate_scenarios`
- `domain_definitions`
- `scenario_definitions`
- `disambiguation_rules`
- `counter_examples`

### 8.2 Prompt 结构建议 / Prompt Structure Recommendation

建议每个 router prompt 固定包含：

1. 任务目标
2. 场景定义
3. 易混边界
4. 正例
5. 反例
6. 输出 schema
7. 低置信度处理要求

### 8.3 售后 Prompt 的推荐拆分 / Recommended Prompt Split for After-Sales

售后首期建议至少拆成：

- `domain_router_llm`
- `after_sales_router_llm`
- `after_sales_slot_extract_llm`
- `after_sales_decision_boundary`
- `after_sales_handoff_summary`
- `after_sales_apply_boundary_answer`

其中：

- `domain_router_llm` 先判断是否进入售后域
- `after_sales_router_llm` 再判断售后子场景

### 8.4 Few-shot 的位置 / Where Few-Shot Belongs

后续新增场景时，优先补的是：

- 场景定义
- 正例
- 反例
- 澄清例子

而不是先补 `if / else`。

## 9. Skill 与 Harness 的关系 / Relationship Between Skill and Harness

### 9.1 Skill 不替代识别 / Skill Does Not Replace Recognition

`skill` 的职责不是重新理解用户问题，而是承接已经被 router 判定好的场景。

正确顺序应为：

- LLM 识别 `scenario`
- skill router 选择 `skill`
- skill 再决定 prompt、tool、guardrail

### 9.2 Harness 是 skill 的治理层 / Harness Governs Skills

每个 skill 应具备：

- 允许的 scenario 集
- 允许的 prompt 集
- 允许的 tool 集
- 高风险 guardrail
- eval dataset

这样后面新增订单、物流、退款 skill 时，不需要把识别逻辑重新堆进代码里。

## 10. 售后场景首批落地建议 / First Rollout Recommendation for After-Sales

### 10.1 首批范围 / Scope

当前先只覆盖售后 skill，其他场景保留接口，不做同等深度改造。

首批售后子场景：

- `after_sales_apply`
- `after_sales_progress`
- `complaint_escalation`
- `sop_qa`
- `policy_qa`

### 10.2 改造原则 / Rollout Principles

- 售后识别优先切到 LLM 主判
- 售后 `if / else` 识别逻辑逐步退出
- 售后 policy 只保留 schema、阈值、风险和恢复策略
- 售后 eval 必须先于大规模调 prompt

### 10.3 验收标准 / Acceptance Criteria

售后首期改造完成后，应满足：

- 售后主识别不再依赖显式业务关键词分支
- LLM 路由失败时能稳定澄清或兜底
- 高风险售后场景不会被直接强答
- prompt 改动可通过 harness 回归验证
- trace 能看到识别、约束、恢复的完整路径

## 11. 对当前工程的改造建议 / Concrete Repository Changes

### 11.1 `router.py`

建议把 [server/app/services/agents/router.py](/Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/services/agents/router.py) 调整为：

- 保留上下文继承逻辑
- 保留恢复链路入口
- 删除大部分售后业务识别型 `if / else`
- 默认调用 `llm_router`
- 将结果交给 policy validator

### 11.2 `llm_router.py`

建议把 [server/app/services/agents/llm_router.py](/Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/services/agents/llm_router.py) 调整为：

- 从“补判器”升级为“主判器”
- 增加 schema 校验
- 增加 recovery reason
- 支持 domain router 与 sub-scenario router 两级 prompt

### 11.3 `rules.py`

建议把 [server/app/policies/rules.py](/Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/policies/rules.py) 逐步重构为：

- 允许集合
- 置信度阈值
- 风险策略
- 恢复策略

而不是继续增补关键词分类表。

### 11.4 Prompt 模板

建议重构：

- [server/app/prompts/templates/router_llm.v1.txt](/Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/prompts/templates/router_llm.v1.txt)
- [server/app/prompts/templates/after_sales_router_llm.v1.txt](/Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/prompts/templates/after_sales_router_llm.v1.txt)

重点去掉“当前规则结果”的依赖，改成“候选场景定义 + few-shot + 反例”。

## 12. 开发任务建议 / Suggested Development Tasks

建议在现有任务体系中新增或细化以下任务：

### P0

- `R047`：将售后路由从规则优先改为 LLM 主判
- `R048`：新增 router schema / confidence / risk / recovery policy
- `R049`：实现 router recovery ladder
- `R050`：重构售后 router prompts，补足定义、正例、反例

### P1

- `R051`：为售后 LLM 路由新增 replay/eval 数据集
- `R052`：在 trace 中输出 `router_policy` 与 `recovery_path`
- `R053`：实现 domain router -> sub-scenario router 两级路由
- `R054`：将订单 / 物流 / 退款域接入同样模式

## 13. 最终设计原则 / Final Design Principles

后续这个项目在意图识别层应坚持以下原则：

1. 不把业务识别知识继续堆进 `if / else`
2. 把语义理解交给 `LLM + Prompt`
3. 把系统边界交给 `Harness Policy`
4. 把异常处理交给 `Recovery Ladder`
5. 把稳定性验证交给 `Eval Harness`

一句话总结：

**识别靠 LLM，约束靠 Harness，恢复靠 Ladder，演进靠 Eval。**
