# 电商客服 Agent 统一模型网关设计方案

## 1. 文档信息

- 文档名称：电商客服 Agent 统一模型网关设计方案
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-25
- 适用范围：当前仓库 `intelligent-customer-service`
- 关联文档：
  - `docs/ecommerce-agent-enterprise-runtime-review.md`
  - `docs/ecommerce-agent-tech-selection.md`
  - `docs/ecommerce-agent-runtime-task-list.md`

## 2. 文档目的

本文档用于明确当前项目在接入大模型时的统一抽象方案，重点回答以下问题：

- 不同模型厂商的请求协议和返回结构不一致时，项目应该如何统一封装
- `LangGraph`、`LangChain`、项目自定义网关三者分别负责什么
- 当前项目为什么不适合让业务节点直接依赖模型 SDK
- 后续切换 `OpenAI / GLM / 千问 / 豆包` 时，如何做到业务改动最小
- 首期哪些节点应该先接 LLM，哪些节点必须继续保持规则化

## 3. 核心结论

### 3.1 当前项目的最优方案

当前项目最优方案不是“每个节点直接调用某家模型”，也不是“把 LangChain 当成项目唯一抽象层”，而是：

**`LangGraph 工作流 + 项目级 Model Gateway + LangChain Adapter + 多 Backend Profile`**

### 3.2 三层职责边界

- `LangGraph`
  - 负责工作流编排、状态流转、节点顺序、分支控制
- `LangChain`
  - 负责底层模型调用抽象、消息对象、structured output、stream 接口
- `Model Gateway`
  - 负责项目级控制权，包括 backend 选择、fallback、错误归一化、trace、schema 校验

### 3.3 统一封装的必要性

不同模型厂商在以下方面存在天然差异：

- 请求协议
- 消息结构
- 参数命名
- tool calling 能力
- structured output 能力
- usage 统计字段
- finish reason
- 错误码与限流行为

因此，企业级项目必须引入统一模型封装层，上层业务节点只依赖项目定义的统一协议，不直接依赖厂商协议。

## 4. 方案背景

### 4.1 当前项目已有能力

当前仓库已经具备较完整的企业级客服 runtime 骨架，包括：

- `LangGraph` 工作流编排
- `route_check / decision / tool / retrieval / evidence / answer_check / guardrail`
- `trace` 与日志落库
- 规则型路由与可回答性控制
- 工具调用与 RAG 分流

当前最核心的演进目标，不是继续叠加规则，而是：

**在不破坏现有企业级可控链路的前提下，引入可替换的大模型能力。**

### 4.2 当前项目面临的问题

如果业务节点直接调用 OpenAI SDK 或其他厂商 SDK，会带来以下问题：

- 节点和供应商耦合
- 后续切换模型时改动面大
- trace、fallback、usage 难统一
- structured output 校验逻辑分散
- provider 错误处理不一致

因此，需要把模型接入从业务节点中剥离出来。

## 5. 总体架构设计

### 5.1 分层结构

建议采用以下五层结构：

1. `Workflow Layer`
2. `Node Service Layer`
3. `Model Gateway Layer`
4. `Adapter Layer`
5. `Backend Profile Layer`

### 5.2 推荐链路

推荐链路如下：

`LangGraph 节点 -> Node Service -> Model Gateway -> LangChain Adapter -> Backend`

其中：

- `Backend` 可以是：
  - `openai_prod`
  - `glm4`
  - `qwen_plus`
  - `doubao_pro`

### 5.3 为什么这是当前项目最优结构

因为该结构同时满足以下目标：

- 保留现有 runtime 主干不变
- 统一模型调用入口
- 允许多模型切换
- 允许节点级 fallback
- 允许 trace 和 usage 统一落库
- 避免将厂商差异泄漏到业务层

## 6. 各层职责定义

### 6.1 Workflow Layer

即当前 `LangGraph` 工作流。

职责：

- 编排节点
- 维护 `state`
- 控制分支
- 保持企业级可控链路

不负责：

- 厂商协议兼容
- 模型请求构造细节
- SDK 调用细节

### 6.2 Node Service Layer

即 `router`、`response` 等节点内部的 LLM 使用入口。

职责：

- 准备节点级输入
- 定义节点级 schema
- 调用 `Model Gateway`
- 接收标准化返回

不负责：

- 直接拼接 provider-specific 请求
- 直接处理 SDK 异常
- 自己做 fallback 到其他模型

### 6.3 Model Gateway Layer

这是项目的核心统一模型入口。

职责：

- 接收节点级请求
- 根据策略选择 backend
- 执行 fallback
- 统一 usage
- 统一 finish reason
- 统一 provider 错误
- 做 schema 校验
- 补充 trace 字段

### 6.4 Adapter Layer

Adapter 层建议首期优先采用 `LangChain` 实现。

职责：

- 调用 `init_chat_model`
- 承担统一消息协议映射
- 承担结构化输出接入
- 承担基础 `invoke / stream / bind_tools` 调用

### 6.5 Backend Profile Layer

该层定义所有可选模型后端。

职责：

- 配置 backend 名称
- 配置 provider type
- 配置 model 名称
- 配置鉴权与 base URL
- 描述 backend 能力

## 7. LangChain 在当前项目中的定位

### 7.1 适合交给 LangChain 的能力

- 统一 chat model 抽象
- 统一消息对象
- 统一 `invoke / stream / async`
- `with_structured_output`
- `bind_tools`
- 多 provider 初始化

### 7.2 不适合完全交给 LangChain 的能力

- backend 路由策略
- fallback 策略
- 企业级 trace 字段定义
- provider 错误码归一化
- 节点级 schema 约束
- 业务级回答许可控制
- 成本与策略控制

### 7.3 结论

LangChain 应作为**模型适配层工具**使用，而不是项目级业务抽象。

## 8. Backend 统一抽象方案

### 8.1 为什么不用“provider”命名

当前项目后续可能同时存在：

- OpenAI 官方
- OpenAI 兼容协议的第三方服务
- 同一厂商下多个不同环境

因此推荐使用 `backend` 概念，而不是简单使用 `provider`。

例如：

- `openai_prod`
- `openai_test`
- `glm4`
- `qwen_plus`
- `doubao_pro`

### 8.2 Backend Profile 建议字段

每个 backend profile 至少包含以下字段：

- `name`
- `type`
- `model`
- `api_key`
- `base_url`
- `timeout_seconds`
- `supports_structured_output`
- `supports_tool_calling`
- `supports_stream`

### 8.3 推荐支持的 backend type

首期推荐两类：

1. `mock`
2. `openai_compatible`

原因：

- `mock` 适合本地联调和无密钥环境
- `openai_compatible` 能覆盖大量主流模型服务

后续按需扩展：

- `anthropic_native`
- `google_native`
- `ollama_native`

## 9. 统一请求与统一返回设计

### 9.1 统一请求对象

网关层建议统一成如下语义对象：

- `task`
- `messages`
- `backend`
- `model`
- `temperature`
- `max_output_tokens`
- `response_format`
- `metadata`

### 9.2 统一返回对象

网关层建议统一返回以下字段：

- `backend`
- `model`
- `output_text`
- `parsed_json`
- `tool_calls`
- `usage`
- `finish_reason`
- `raw`

### 9.3 统一错误类型

建议至少统一成以下错误域：

- `timeout`
- `auth_error`
- `rate_limit`
- `invalid_response`
- `unsupported_backend`
- `backend_unavailable`

## 10. 节点接入策略

### 10.1 P0 先接两个节点

建议 P0 只接两个 LLM 节点：

1. `router`
2. `response`

原因：

- 它们分别负责“理解”和“表达”
- 用户感知最明显
- 对现有工作流侵入最小

### 10.2 Router 节点的职责

Router 节点接 LLM 后，建议只输出固定结构：

- `intent`
- `scenario`
- `confidence`
- `is_multi_intent`
- `decision_reason`

LLM Router 的结果仍需经过：

- schema 校验
- `route_check`
- 规则 fallback

### 10.3 Response 节点的职责

Response 节点接 LLM 后，建议只输出固定结构：

- `answer`
- `grounded`
- `tone`
- `answer_strategy`

最终仍需经过：

- `guardrail`
- 风险与动作控制
- 规则 fallback

### 10.4 暂不接 LLM 的节点

以下节点建议继续保持规则化：

- `route_check`
- `decision`
- `tool_planner`
- `tool_executor`
- `retrieval`
- `evidence`
- `answer_check`
- `guardrail`

原因是这些节点承担的是：

- 企业级稳定性
- 可控性
- 风险兜底
- 可审计性

## 11. Fallback 设计

### 11.1 Router fallback

Router 的执行顺序建议为：

1. 调用 LLM Router
2. 校验 JSON schema
3. 校验 `scenario` 枚举合法性
4. 如果失败，回退到当前规则 Router
5. 最终仍经过 `route_check`

### 11.2 Response fallback

Response 的执行顺序建议为：

1. 调用 LLM Response
2. 校验输出不为空
3. 校验输出未越权
4. 如果失败，回退到当前模板式 Response
5. 最终仍经过 `guardrail`

### 11.3 Backend fallback

Model Gateway 支持 backend 级降级：

1. 主 backend
2. 备用 backend
3. `mock`
4. 规则逻辑兜底

## 12. Trace 与可观测设计

### 12.1 必须新增的字段

建议在 trace / response log 中补齐以下字段：

- `llm_backend`
- `llm_model`
- `llm_task`
- `llm_latency_ms`
- `llm_usage`
- `llm_parse_status`
- `llm_fallback_from`
- `llm_fallback_reason`

### 12.2 记录原则

- 记录“这次用了哪个 backend”
- 记录“是否发生 fallback”
- 记录“是模型失败还是 schema 失败”
- 记录“本次 token 和时延”

## 13. 当前项目的实施顺序

### 13.1 P0

- 定义统一 `Model Gateway` 协议
- 定义 backend profile 结构
- 增加 `mock + openai_compatible` 两类 adapter
- 先接 `router`

### 13.2 P1

- 给 `router` 跑 bad case 回归
- 补 trace 字段
- 接 `response`

### 13.3 P2

- 根据实际兼容情况补 `qwen/glm/doubao` 专属 adapter
- 评估是否将 `query rewrite` 也纳入模型能力

## 14. 对当前项目的最终建议

### 14.1 最优方案判断

对当前仓库来说，最优方案不是：

- 业务节点直接接厂商 SDK
- 让 LangChain 直接成为项目业务抽象
- 一上来就把所有节点模型化

而是：

**`LangGraph 管流程，LangChain 管模型适配，Model Gateway 管企业级控制。`**

### 14.2 为什么这是最优方案

因为它同时满足：

- 多模型兼容
- 供应商可替换
- runtime 主链路稳定
- 企业级 trace 可保留
- fallback 机制可落地

### 14.3 适配当前阶段

当前项目仍处于“本地联调 + 企业级 runtime 打底”阶段，因此最适合采用：

- 规则化主干
- 小范围 LLM 增强
- 统一网关先行

而不是直接全面模型化。

## 15. 后续待落地项

建议下一阶段继续补两类文档：

1. `router` 节点输入输出 schema 设计
2. `response` 节点输入输出 schema 设计

建议下一阶段代码实现顺序：

1. `Model Gateway`
2. `Router LLM Adapter`
3. `Router fallback`
4. `Response LLM Adapter`
5. `Trace 字段补齐`

