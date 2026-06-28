# 实测记录：Understand 层接 LM Studio (qwen3-4b) — 2026-06-27

## 环境

- 后端：LM Studio，`qwen/qwen3-4b-2507`，`http://127.0.0.1:1234/v1`
- 开关：`AGENT_UNDERSTAND_LLM_ENABLED=true`，置信地板 0.6
- 全部走真实 LLM，未注入桩。

## 实测结果（6 条对话类消息，全部正确短路）

| 输入 | dialog_act | 路径 | 回复 |
|---|---|---|---|
| 你是机器人吗 | identity | understand→response | 身份 + 能力范围 |
| 你是谁能做什么 | identity | 短路 | 同上（**旧关键词表 miss，LLM 命中**） |
| 帮我订个外卖 | boundary | 短路 | 礼貌拒绝 + 引导回平台业务 |
| 帮我抢演唱会门票 | boundary | 短路 | 同上（**旧关键词表 miss，LLM 命中**） |
| 订单号 A12345 | clarify | 短路 | "您是想查询订单A12345的物流信息，还是其他相关情况？"（**LLM 自造问句**） |
| 嗯嗯在吗 | chitchat | 短路 | 在的～引导回业务 |

## 关键收益（相比旧关键词 shell）

1. **泛化**：`帮我抢演唱会门票`、`你是谁能做什么` 这类不在关键词表里的输入，LLM 都判对了；旧 shell 会 miss 并错误吸进业务链路。
2. **裸实体不再被自动执行**：`订单号 A12345` 先反问，且反问句由 LLM 结合上下文现造，不是模板。
3. **业务链路被绕过**：`nodes=['context','understand','response','guardrail']`，router/decision/tool 全部不跑，省延迟省 token。

## 实测中发现并修复的两个问题

1. **LM Studio json_schema 硬编码成 router 字段**：`_build_json_response_format` 不分 task，understand 调用被强制成 router schema（`is_multi_intent` 等），导致永远不产出 `dialog_act`。
   修复：改为 task-aware，`task=="understand"` 走 understand schema（含 dialog_act enum）。
2. **小模型输出不稳定**：qwen3-4b 会带 `<think>` 标签或 prose。
   修复：`_extract_json_object` 先剥 `<think>`，再做 balanced `{...}` 抽取，fast-path 失败才 fallback。

## 回归

- `pytest`: 218 passed
- `run_baseline` (flag off): 7/7 (100%) — flag 关时零行为变更
