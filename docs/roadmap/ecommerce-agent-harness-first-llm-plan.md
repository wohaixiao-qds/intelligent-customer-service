# Harness-First + LLM 架构改造方案

## 1. 文档信息

- 文档名称：电商客服 Agent —— Harness-First + LLM 架构改造方案
- 版本：v1.0
- 状态：执行中
- 更新时间：2026-06-27
- 适用范围：`intelligent-customer-service/server`
- 关联文档：
  - [ecommerce-agent-conversation-shell-design.md](../design/ecommerce-agent-conversation-shell-design.md)

---

## 2. 目标 / Goals

构建一个**既能干活、又能接得住客户的话**的电商客服 Agent：

- **能干活**：意图明确时，正确调用工具 / 检索，给出可执行结果，副作用安全、可审计。
- **接得住话**：指代、省略、闲聊、身份、越界、追问衔接，都能像人一样自然承接，不靠关键词枚举。

非目标：不重写售后域规则本体；不替换 LangGraph 编排；不推翻已有的持久化状态结构。

---

## 3. 现状诊断 / Diagnosis

当前 runtime 是一条 12 节点的线性规则链：`context → router → skill_router → route_check → decision → tool_planner → tool_executor → retrieval → evidence → answer_check → response → guardrail`。

三个结构性问题：

1. **规则替 LLM 思考**：意图判定、回指、衔接、边界、澄清全是关键词 / 正则（`decision.py` / `continuity.py` / `conversation_shell.py` / `context_builder.py`）。泛化差，"然后捏""帮我抢票""我上次那个退货的"全部 miss。
2. **LLM 只在末端润色且不带历史**：`llm_response.py` 只传 system + 当前一句，`recent_messages` 没进上下文。澄清 / 工具 / 回指回复全是模板墙（`response.py` 的 `_build_clarify_message`）。
3. **harness 测不到对话质量**：`runner.py` 把 LLM mock 成 `None`，`judge.py` 只有结构化断言。"像不像人"没有反馈回路。

---

## 4. 方法论 / Methodology：Harness-First

**能力来自 LLM 架构；harness-first 让这个改造可度量、可回滚、不盲目。** 二者必须组合：

- 只做架构 → 盲改，靠拍脑袋辩论，回归悄悄劣化。
- 只做 harness → 精准度量一个仍然很烂的系统。

执行顺序：**先把当前系统全链路打点 → 建能度量目标的 eval 回路 → 跑 baseline → 再让 LLM 架构改造在 eval 回路里被分数驱动。** 架构图不是"设计"，而是"目前在 harness 上跑分最高的候选"。

harness 自身的失败模式（必须防御）：

- rubric 不等于目标（优化分数 ≠ 用户满意）。
- golden 集有想象力上限 → 必须配线上采样回流。
- LLM-judge 偏见 / 成本 → 需要校准，不能每个 case 都判。
- **只测质量不测成本/延迟 → 纸上达标、上线翻车**。成本、延迟、并发必须和自然度一起进 harness。

---

## 5. 目标架构 / Target Architecture

把 12 节点压成 **3 个 LLM 节点 + 1 个执行循环 + 2 个确定性闸门**：

```
message+history → 0.预处理(确定性,事实注入) → 1.Understand(LLM,带历史,结构化)
                                          → 2.PolicyGate(确定性,5-8条不变量)
                                          → 3.ExecuteLoop(≤2-3轮: LLM规划→确定性执行器→观察)
                                          → 4.Synthesize(LLM,大模型,persona+历史,流式)
                                          → 5.Guardrail(分类器+确定性门)
                                          → answer
```

| 层 | 谁来做 | 职责 |
|---|---|---|
| 预处理 | 确定性 | 正则只做事实注入（出现单号→候选 fact），不参与意图 |
| Understand | LLM（小模型） | `dialog_act / intent / facts / slots_status / needs / continue_strength / confidence` |
| PolicyGate | 确定性 if/else | 强制 handoff / 风险阈值 / 循环预算 / 能力边界置信地板 |
| ExecuteLoop | LLM 规划 + 确定性执行 | LLM 出 tool_calls，执行器做 schema/鉴权/超时/幂等 |
| Synthesize | LLM（大模型） | persona + 历史 + 本轮推理 + 工具结果 → 自然回复（流式） |
| Guardrail | 分类器 + 确定性门 | 进/出内容安全，citation 落地校验（反幻觉） |

**if/else 不消灭，只收敛到 5–8 条安全/业务不变量。** 所有"对话感"的 if/else（cue 列表、场景分支、模板墙）删除。

---

## 6. Understand 层输出 schema

一次 LLM 调用，带近 6–8 轮历史 + 持久化 state，输出固定 schema：

```json
{
  "dialog_act": "execute | clarify | recall | identity | boundary | chitchat",
  "intent": "order_tracking | refund_progress | after_sales_apply | policy_qa | ...",
  "facts": { "order_id": "A12345", "after_sales_type": "退货" },
  "slots_status": { "filled": ["order_id"], "missing": ["issue_description"] },
  "ready_to_execute": false,
  "one_question": "想查物流、退款还是发起售后？",
  "continue_strength": "hard | soft | none",
  "confidence": 0.82,
  "reason": "用户只甩了一个单号，上一轮没有明确诉求"
}
```

直接替代：`conversation_shell` 的 cue 列表、`continuity` 的回指 cues、`decision` 的 question/action cues 与 answerability_guard、`context_builder` 的意图部分。"裸实体别执行"由 `ready_to_execute=false` + `one_question` 天然解决且泛化。

---

## 7. PolicyGate（唯一保留 if/else 的地方）

```python
if scenario in FORCED_HANDOFF:        → handoff
if risk_level == "high":               → handoff
if understand.confidence < FLOOR:      → handoff
if loop_count > MAX_LOOP:              → handoff
if tool_not_allowed(intent, tenant):   → clarify
# 否则尊重 LLM 的 dialog_act
```

---

## 8. 状态骨架收敛

保留 `PersistedConversationState` / `task_card` 作为类型化脊柱。五套并行词汇（`shell_mode` / `continuity_mode` / `conversation_stage` / `clarify_reason_code` / `dialog_act`）收敛成一组：`dialog_act` + `intent` + `slots_status` + `continue_strength`。LLM 通过结构化输出写 state，确定性层强制 merge（正则注入的事实 override LLM 低置信抽取）。task_card 由 Understand 直接产出。

---

## 9. 评估回路 / Eval Loop

1. **全链路 cassette 录制**：每次 LLM 调用 I/O 落盘，CI 确定性回放（替换 mock None）。
2. **结构化 judge**（保留）：`dialog_act / intent / slots_status / tool_calls`。
3. **LLM-judge 维度**：自然度 / 共情 / 答非所问 / 是否真解决 / citation 落地。
4. **多轮回归集**：沿用 conversation-shell 文档 §11 的样例（boundary follow-up、hard continue、bare-slot clarify），测真实回复行为。
5. **成本/延迟维度**：每轮延迟、LLM 调用次数、token 必须进报告。

---

## 10. 成本与延迟

- 常见路径 = Understand（小）+ Synthesize（大）= 2 次重调用 + 可选 1 次工具轮。
- 复用 `model_router` / `llm_router`：小模型管理解，大模型管规划+表达。
- persona / system prompt 走 prompt cache。

---

## 11. 开发计划 / Development Plan

每个阶段独立可上线、可回滚、有验收线（eval delta）。

### Phase 0 — Observability + Eval Capability（零行为变更）

> 目的：让黑盒透明，建度量，跑 baseline。不改变任何 runtime 行为，不破坏现有测试。

| 步骤 | 交付物 | 验收 |
|---|---|---|
| 0.1 LLM 调用埋点 + cassette | gateway 层 request-scoped recorder（contextvar）；`WorkflowRunResult.llm_calls`；cassette 录制/回放目录 | 无 recorder 时完全透明；全量 pytest 通过 |
| 0.2 harness 扩展质量/延迟/成本 | `HarnessExpectation` 可选质量断言；judge 增加延迟/调用次数/token 统计；baseline reporter | 现有用例断言不变；新统计可输出 |
| 0.3 baseline 归档 | 跑全部 scenarios+replays，落盘 `docs/baselines/baseline-<date>.json` | 基线报告生成；现有测试全绿 |

### Phase 1 — Understand 层 LLM 化（flag 后）

- 新增 `understand` 节点，小模型 + 历史 + state → 结构化 schema。
- feature flag `agent_understand_llm_enabled`，旧规则链路保留 fallback。
- cassette 回归，eval delta 达标才放开。

### Phase 2 — Synthesize 统一表达层 + 流式

- persona + 历史 + 本轮理解 + 工具结果 → 自然回复，SSE token 流。
- 删 `response.py` 模板墙与 `_build_clarify_message` 的 if/else，模板降级 fallback。

### Phase 3 — 状态词汇收敛 + LLM-judge 接入

- 收敛为一组词汇；task_card 由 Understand 产出。
- harness 接真实 LLM-judge 维度，cassette 回放保证 CI 确定性。

### Phase 4 — Execute 循环 LLM 化 + 护栏收尾

- Execute 循环 LLM 规划化 + 检索反幻觉校验。
- 情绪信号入 PolicyGate，persona 动态切换，双侧 guardrail。

---

## 12. 当前执行范围

本次会话执行 **Phase 0（0.1 / 0.2 / 0.3）**：埋点 + 评估扩展 + baseline。这是后续一切 LLM 化改造的安全地基，零行为变更、可验证。
