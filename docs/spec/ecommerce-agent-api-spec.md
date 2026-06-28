# 电商智能客服 Agent API 接口文档

## 1. 文档信息

- 文档名称：电商智能客服 Agent API 接口文档
- 版本：v1.0
- 状态：初稿
- 更新时间：2026-06-24
- 关联需求：`ecommerce-agent-requirements.md`
- 关联架构：`../design/ecommerce-agent-architecture.md`

## 2. 设计目标

本接口文档用于定义前后端交互边界，覆盖以下能力：

- 对话请求与会话查询
- 知识库管理
- Trace 查询
- 用户反馈提交

MVP 阶段统一采用 `REST API + JSON`。

## 3. 通用约定

### 3.1 Base URL

示例：

- `/api`

### 3.2 通用请求头

- `Content-Type: application/json`
- `Authorization: Bearer <token>`  
  MVP 阶段可先保留接口，不强制实现复杂鉴权

### 3.3 通用响应结构

```json
{
  "code": "OK",
  "message": "success",
  "data": {}
}
```

### 3.4 通用错误结构

```json
{
  "code": "VALIDATION_ERROR",
  "message": "request payload is invalid",
  "data": null
}
```

### 3.5 常见状态码

- `200 OK`
- `201 Created`
- `400 Bad Request`
- `404 Not Found`
- `422 Unprocessable Entity`
- `500 Internal Server Error`

## 4. 数据模型摘要

### 4.1 MessageItem

```json
{
  "id": "uuid",
  "role": "user",
  "content": "这个耳机进水了还能保修吗？",
  "createdAt": "2026-06-24T10:00:00Z"
}
```

### 4.2 CitationItem

```json
{
  "documentId": "uuid",
  "chunkId": "uuid",
  "title": "蓝牙耳机保修规则",
  "category": "policy"
}
```

### 4.3 TraceNodeItem

```json
{
  "nodeName": "guardrail_agent",
  "status": "success",
  "durationMs": 132,
  "inputSummary": {},
  "outputSummary": {}
}
```

## 5. Chat API

### 5.1 创建或继续对话

`POST /api/chat`

用途：

- 用户发起新问题
- 或在已有会话中继续追问

请求体：

```json
{
  "sessionId": "optional-uuid",
  "userId": "u_10001",
  "channel": "web",
  "message": "这个商品用了优惠券还能退吗？",
  "context": {
    "recentMessages": [
      {
        "role": "user",
        "content": "我昨天买了一个耳机"
      }
    ]
  }
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| sessionId | string | 否 | 不传则创建新会话 |
| userId | string | 否 | 用户标识 |
| channel | string | 是 | 渠道标识 |
| message | string | 是 | 用户当前问题 |
| context | object | 否 | 可选附加上下文 |

成功响应：

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "sessionId": "uuid",
    "answer": "根据当前活动规则，优惠券使用后仍可申请退货，但退款金额会按实际支付金额计算。",
    "confidence": 0.91,
    "action": "reply",
    "citations": [
      {
        "documentId": "uuid",
        "chunkId": "uuid",
        "title": "优惠券使用规则",
        "category": "campaign"
      },
      {
        "documentId": "uuid",
        "chunkId": "uuid",
        "title": "退货退款政策",
        "category": "policy"
      }
    ],
    "traceSummary": {
      "intent": "policy",
      "retrievalConfidence": 0.88,
      "riskLevel": "low"
    },
    "createdAt": "2026-06-24T10:00:00Z"
  }
}
```

可能的 `action`：

- `reply`
- `clarify`
- `handoff`

### 5.2 查询会话详情

`GET /api/chat/{sessionId}`

用途：

- 获取某个会话的消息历史与最近一次回答结果

路径参数：

- `sessionId`

成功响应：

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "sessionId": "uuid",
    "status": "active",
    "messages": [
      {
        "id": "uuid",
        "role": "user",
        "content": "这个商品用了优惠券还能退吗？",
        "createdAt": "2026-06-24T10:00:00Z"
      },
      {
        "id": "uuid",
        "role": "assistant",
        "content": "根据当前活动规则，优惠券使用后仍可申请退货。",
        "createdAt": "2026-06-24T10:00:01Z"
      }
    ]
  }
}
```

### 5.3 查询会话列表

`GET /api/chat`

查询参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| page | int | 否 | 默认 1 |
| pageSize | int | 否 | 默认 20 |
| userId | string | 否 | 按用户筛选 |

## 6. Knowledge API

### 6.1 查询知识列表

`GET /api/knowledge`

查询参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| category | string | 否 | product/policy/campaign/sop |
| status | string | 否 | draft/published/disabled |
| keyword | string | 否 | 标题或内容关键字 |
| page | int | 否 | 默认 1 |
| pageSize | int | 否 | 默认 20 |

成功响应：

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": "uuid",
        "title": "退货退款政策",
        "category": "policy",
        "status": "published",
        "priority": 90,
        "currentVersion": "v1.2",
        "updatedAt": "2026-06-24T10:00:00Z"
      }
    ],
    "pagination": {
      "page": 1,
      "pageSize": 20,
      "total": 1
    }
  }
}
```

### 6.2 查询知识详情

`GET /api/knowledge/{id}`

成功响应：

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid",
    "title": "退货退款政策",
    "category": "policy",
    "tags": ["refund", "return"],
    "source": "客服规则中心",
    "status": "published",
    "priority": 90,
    "effectiveFrom": "2026-06-01T00:00:00Z",
    "effectiveTo": null,
    "currentVersion": {
      "id": "uuid",
      "version": "v1.2",
      "content": "......"
    }
  }
}
```

### 6.3 新增知识

`POST /api/knowledge`

请求体：

```json
{
  "title": "退货退款政策",
  "category": "policy",
  "tags": ["refund", "return"],
  "source": "客服规则中心",
  "priority": 90,
  "effectiveFrom": "2026-06-01T00:00:00Z",
  "effectiveTo": null,
  "content": "签收后7天内，在符合条件的情况下可申请退货。"
}
```

成功响应：

```json
{
  "code": "OK",
  "message": "created",
  "data": {
    "id": "uuid",
    "status": "draft",
    "version": "v1.0"
  }
}
```

### 6.4 更新知识

`PUT /api/knowledge/{id}`

用途：

- 更新文档基础信息
- 更新时通常会产生新版本

请求体：

```json
{
  "title": "退货退款政策",
  "priority": 95,
  "content": "签收后7天内，在符合条件的情况下可申请退货退款。",
  "changeSummary": "补充退款说明"
}
```

### 6.5 发布知识

`POST /api/knowledge/{id}/publish`

请求体：

```json
{
  "versionId": "uuid"
}
```

成功后效果：

- 将指定版本设为激活版本
- 重建对应分片 embedding
- 更新 `current_version_id`

### 6.6 下线知识

`POST /api/knowledge/{id}/disable`

请求体：

```json
{
  "reason": "活动过期"
}
```

## 7. Trace API

### 7.1 查询某次会话 Trace

`GET /api/traces/{sessionId}`

成功响应：

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "sessionId": "uuid",
    "query": "这个商品用了优惠券还能退吗？",
    "intent": "policy",
    "retrieval": {
      "confidence": 0.88,
      "hits": [
        {
          "chunkId": "uuid",
          "title": "优惠券使用规则",
          "score": 0.92
        }
      ]
    },
    "response": {
      "confidence": 0.91,
      "action": "reply",
      "riskLevel": "low"
    },
    "nodes": [
      {
        "nodeName": "orchestrator_agent",
        "status": "success",
        "durationMs": 51,
        "inputSummary": {},
        "outputSummary": {}
      },
      {
        "nodeName": "retrieval_agent",
        "status": "success",
        "durationMs": 143,
        "inputSummary": {},
        "outputSummary": {}
      }
    ]
  }
}
```

### 7.2 查询 Trace 列表

`GET /api/traces`

查询参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| page | int | 否 | 默认 1 |
| pageSize | int | 否 | 默认 20 |
| intent | string | 否 | 按意图过滤 |
| action | string | 否 | 按结果动作过滤 |

## 8. Feedback API

### 8.1 提交反馈

`POST /api/feedback`

请求体：

```json
{
  "sessionId": "uuid",
  "responseLogId": "uuid",
  "feedbackType": "unhelpful",
  "comment": "回答没有解释优惠券失效条件"
}
```

成功响应：

```json
{
  "code": "OK",
  "message": "created",
  "data": {
    "id": "uuid"
  }
}
```

## 9. 校验规则建议

### 9.1 Chat API

- `message` 不可为空
- `channel` 必须在允许范围内
- `sessionId` 存在时应校验会话是否存在

### 9.2 Knowledge API

- `title` 不可为空
- `category` 必须合法
- `content` 不可为空
- `effectiveTo` 不可早于 `effectiveFrom`

### 9.3 Feedback API

- `feedbackType` 必须合法
- `sessionId` 与 `responseLogId` 必须匹配

## 10. 错误码建议

| 错误码 | 含义 |
| --- | --- |
| `OK` | 成功 |
| `VALIDATION_ERROR` | 参数校验失败 |
| `SESSION_NOT_FOUND` | 会话不存在 |
| `KNOWLEDGE_NOT_FOUND` | 知识不存在 |
| `VERSION_NOT_FOUND` | 版本不存在 |
| `TRACE_NOT_FOUND` | Trace 不存在 |
| `MODEL_CALL_FAILED` | 模型调用失败 |
| `INTERNAL_ERROR` | 系统内部错误 |

## 11. MVP 接口范围

首期建议至少实现以下接口：

- `POST /api/chat`
- `GET /api/chat/{sessionId}`
- `GET /api/knowledge`
- `POST /api/knowledge`
- `PUT /api/knowledge/{id}`
- `POST /api/knowledge/{id}/publish`
- `GET /api/traces/{sessionId}`
- `POST /api/feedback`

## 12. 后续扩展建议

- 增加 `DELETE /api/knowledge/{id}` 或软删除接口
- 增加知识版本列表查询接口
- 增加知识导入接口
- 增加会话搜索和日志筛选接口
- 增加 Agent 节点级调试接口

## 13. 结论

本接口文档覆盖了当前需求下最核心的对话、知识管理、Trace 查询和反馈能力，能够支撑前端页面、后端服务和 Agent 主链路的基本联调。MVP 阶段优先保证接口清晰、结构稳定和返回字段可观测，后续再逐步扩展真实业务能力。

