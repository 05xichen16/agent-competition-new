# OpenAI / Anthropic 协议讲解与 SDK 使用
## 以及代码工具的大模型配置指南

---

## 目录

1. [核心概念：协议与架构](#1-核心概念协议与架构)
2. [OpenAI API 协议](#2-openai-api-协议)
3. [Anthropic API 协议](#3-anthropic-api-协议)
4. [协议兼容性说明](#4-协议兼容性说明)
5. [SDK 使用详解](#5-sdk-使用详解)
6. [代码工具配置指南](#6-代码工具配置指南)
7. [最佳实践与注意事项](#7-最佳实践与注意事项)

---

## 1. 核心概念：协议与架构

### 1.1 什么是 API 协议？

**协议（Protocol）是 API 服务层的接口规范**，定义了：
- 请求的格式（JSON 结构、字段名称）
- 响应的格式
- 端点路径（如 `/v1/chat/completions`）

**协议 ≠ 模型本身**。同一个模型可以通过不同的协议暴露 API。

### 1.2 架构分层理解

```
┌─────────────────────────────────────────────────────────────┐
│                        用户 / SDK                            │
│                                                             │
│   client.chat.completions.create(                           │
│       model="gpt-4o",                                       │
│       messages=[{"role": "user", "content": "你好"}]         │
│   )                                                         │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          │ HTTP 请求 (OpenAI 协议格式)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                     API 服务层 (协议层)                       │
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │  1. 接收请求、解析协议                                │   │
│   │  2. 验证 API Key、权限检查                            │   │
│   │  3. 将 messages 格式化为模型输入                      │   │
│   │  4. 调用模型推理                                      │   │
│   │  5. 将模型输出格式化为协议响应                        │   │
│   │  6. 返回给用户                                        │   │
│   └─────────────────────────────────────────────────────┘   │
│                                                             │
│   这里的"协议"就是 API 服务层的接口规范                      │
│   OpenAI 协议 / Anthropic 协议 → 不同的输入输出格式          │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          │ 内部调用
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      模型层 (推理引擎)                        │
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │              大语言模型 (神经网络权重)                 │   │
│   │                                                     │   │
│   │   输入: token 序列 [你, 好, ...]                     │   │
│   │   输出: token 序列 [你, 好, 呀, ...]                 │   │
│   │                                                     │   │
│   │   模型本身不关心协议，只关心 token in/out            │   │
│   └─────────────────────────────────────────────────────┘   │
│                                                             │
│   推理引擎: vLLM, TensorRT-LLM, llama.cpp, Triton...        │
└─────────────────────────────────────────────────────────────┘
```

### 1.3 分层详解

| 层级 | 是什么 | 关心什么 | 不关心什么 |
|------|--------|----------|------------|
| **模型层** | 神经网络权重 | Token 输入/输出 | 协议、HTTP、API 格式 |
| **推理引擎** | 加载模型、高效推理 | 批处理、显存优化 | 具体协议格式 |
| **API 服务层** | HTTP 服务 | 协议解析、鉴权、格式转换 | 模型内部计算 |
| **协议** | 接口规范 | 请求/响应格式 | 具体实现 |

### 1.4 为什么有协议兼容？

```
DeepSeek 的 API 服务层：
┌────────────────────────────────────────┐
│  "我的模型很厉害，但为了让用户方便，     │
│   我让 API 服务层兼容 OpenAI 协议，     │
│   这样用户不用改代码就能用"             │
└────────────────────────────────────────┘
                    │
                    ▼
     模型层：DeepSeek-V3（神经网络）
     推理引擎：vLLM
     API 层：兼容 OpenAI 协议
```

**同一个模型可以暴露不同协议的 API：**
- DeepSeek 模型 + OpenAI 协议 API ✅
- Llama3 模型 + OpenAI 协议 API (Ollama) ✅
- Claude 模型 + Anthropic 协议 API ✅

---

## 2. OpenAI API 协议

### 1.1 核心概念

OpenAI API 是目前最广泛采用的 LLM API 标准，被众多模型提供商兼容（如 Azure OpenAI、DeepSeek、通义千问、Moonshot 等）。

### 1.2 Chat Completions API

**请求格式：**

```http
POST /v1/chat/completions HTTP/1.1
Host: api.openai.com
Authorization: Bearer sk-xxx
Content-Type: application/json

{
  "model": "gpt-4o",
  "messages": [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello!"}
  ],
  "temperature": 0.7,
  "max_tokens": 1024,
  "stream": false
}
```

**核心参数说明：**

| 参数 | 类型 | 说明 |
|------|------|------|
| `model` | string | 模型名称，如 `gpt-4o`, `gpt-4o-mini` |
| `messages` | array | 对话消息数组 |
| `temperature` | float | 随机性控制 (0-2)，越高越随机 |
| `max_tokens` | int | 最大输出 token 数 |
| `stream` | bool | 是否流式返回 |
| `top_p` | float | 核采样参数 |
| `frequency_penalty` | float | 重复惩罚 (-2.0 to 2.0) |
| `presence_penalty` | float | 存在惩罚 (-2.0 to 2.0) |

**Messages 格式：**

```json
[
  {"role": "system", "content": "系统提示词"},
  {"role": "user", "content": "用户消息"},
  {"role": "assistant", "content": "助手回复"},
  {"role": "user", "content": "后续问题"}
]
```

### 1.3 流式响应 (SSE)

```
data: {"id":"chatcmpl-xxx","choices":[{"delta":{"content":"Hello"},"index":0}]}

data: {"id":"chatcmpl-xxx","choices":[{"delta":{"content":" world"},"index":0}]}

data: [DONE]
```

### 1.4 Function Calling / Tool Use

```json
{
  "model": "gpt-4o",
  "messages": [...],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "获取指定城市的天气",
        "parameters": {
          "type": "object",
          "properties": {
            "city": {"type": "string", "description": "城市名称"}
          },
          "required": ["city"]
        }
      }
    }
  ]
}
```

**响应示例：**

```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": null,
      "tool_calls": [{
        "id": "call_xxx",
        "type": "function",
        "function": {
          "name": "get_weather",
          "arguments": "{\"city\": \"北京\"}"
        }
      }]
    }
  }]
}
```

### 1.5 Vision 多模态

```json
{
  "model": "gpt-4o",
  "messages": [
    {
      "role": "user",
      "content": [
        {"type": "text", "text": "这张图片里有什么？"},
        {
          "type": "image_url",
          "image_url": {
            "url": "https://example.com/image.jpg"
          }
        }
      ]
    }
  ]
}
```

---

## 2. Anthropic API 协议

### 2.1 核心概念

Anthropic 的 API 设计与 OpenAI 有显著差异，强调**系统提示词独立**和**原生工具调用**。

### 2.2 Messages API

**请求格式：**

```http
POST /v1/messages HTTP/1.1
Host: api.anthropic.com
x-api-key: sk-ant-xxx
anthropic-version: 2023-06-01
Content-Type: application/json

{
  "model": "claude-sonnet-4-20250514",
  "max_tokens": 1024,
  "system": "You are a helpful assistant.",
  "messages": [
    {"role": "user", "content": "Hello!"}
  ]
}
```

**核心参数说明：**

| 参数 | 类型 | 说明 |
|------|------|------|
| `model` | string | 模型名称 |
| `max_tokens` | int | **必填**，最大输出 token |
| `system` | string | 系统提示词（独立字段） |
| `messages` | array | 对话消息 |
| `temperature` | float | 随机性 (0-1) |
| `tools` | array | 工具定义 |
| `tool_choice` | object | 工具选择策略 |

### 2.3 Content Block 格式

Anthropic 使用 **content blocks** 处理多模态内容：

```json
{
  "role": "user",
  "content": [
    {"type": "text", "text": "描述这张图片"},
    {
      "type": "image",
      "source": {
        "type": "base64",
        "media_type": "image/jpeg",
        "data": "base64_encoded_image"
      }
    }
  ]
}
```

### 2.4 Tool Use (原生)

```json
{
  "model": "claude-sonnet-4-20250514",
  "max_tokens": 1024,
  "tools": [
    {
      "name": "get_weather",
      "description": "获取城市天气",
      "input_schema": {
        "type": "object",
        "properties": {
          "city": {"type": "string"}
        },
        "required": ["city"]
      }
    }
  ],
  "messages": [
    {"role": "user", "content": "北京天气怎么样？"}
  ]
}
```

**响应示例：**

```json
{
  "content": [
    {
      "type": "text",
      "text": "我来查一下北京的天气。"
    },
    {
      "type": "tool_use",
      "id": "toolu_xxx",
      "name": "get_weather",
      "input": {"city": "北京"}
    }
  ],
  "stop_reason": "tool_use"
}
```

### 2.5 OpenAI vs Anthropic 对比

| 特性 | OpenAI | Anthropic |
|------|--------|-----------|
| 系统提示词 | `messages` 中的 `system` role | 独立 `system` 字段 |
| 多模态 | `image_url` 类型 | `image` content block |
| 工具调用 | `tool_calls` 数组 | `tool_use` content block |
| max_tokens | 可选 | **必填** |
| 流式格式 | SSE `data:` 行 | SSE `event:` + `data:` |

---

## 4. 协议兼容性说明

### 4.1 兼容 OpenAI 协议的供应商

**绝大多数模型供应商都兼容 OpenAI 协议：**

| 供应商 | 兼容情况 | Base URL |
|--------|----------|----------|
| DeepSeek | ✅ 完全兼容 | api.deepseek.com/v1 |
| Moonshot (Kimi) | ✅ 完全兼容 | api.moonshot.cn/v1 |
| 通义千问 (阿里) | ✅ 兼容模式 | dashscope.aliyuncs.com/compatible-mode/v1 |
| 智谱 GLM | ✅ 完全兼容 | open.bigmodel.cn/api/paas/v4 |
| 百川 | ✅ 完全兼容 | |
| MiniMax | ✅ 完全兼容 | |
| SiliconFlow | ✅ 完全兼容 | api.siliconflow.cn/v1 |
| Azure OpenAI | ✅ 完全兼容 | |
| Ollama (本地) | ✅ 完全兼容 | localhost:11434/v1 |
| vLLM (本地) | ✅ 完全兼容 | |

**结论：学会了 OpenAI 协议，就能用 90% 以上的模型服务。**

### 4.2 Anthropic 协议兼容情况

**Anthropic 协议基本只有 Anthropic 自己在用：**

| 供应商 | 情况 |
|--------|------|
| Anthropic | 原生协议，不兼容 OpenAI |
| 其他厂商 | 几乎都不支持 Anthropic 协议 |

### 4.3 两种协议都支持的平台

| 平台 | 说明 |
|------|------|
| **OpenRouter** | 聚合平台，两种协议都支持，一个 API 访问所有模型 |
| **LiteLLM** | Python 网关库，统一封装各种协议 |
| **One API** | 开源 API 管理平台，协议转换 |

### 4.4 图示总结

```
                    ┌─────────────────┐
                    │   OpenAI 协议   │
                    │   (事实标准)    │
                    └────────┬────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
   ┌────▼────┐         ┌────▼────┐         ┌────▼────┐
   │ DeepSeek│         │ 通义千问 │         │ Moonshot│
   │  Kimi   │         │  智谱   │         │  百川   │
   └─────────┘         └─────────┘         └─────────┘
        ✅                  ✅                  ✅
     换个 base_url 就能用


   ┌─────────────────┐
   │ Anthropic 协议  │
   └────────┬────────┘
            │
   ┌────────▼────────┐
   │   Anthropic     │
   │   (Claude)      │
   └─────────────────┘
         ❌ 独立协议，需要单独 SDK
```

---

## 5. SDK 使用详解

### 3.1 OpenAI Python SDK

**安装：**

```bash
pip install openai
```

**基础使用：**

```python
from openai import OpenAI

client = OpenAI(api_key="sk-xxx")

# 基础对话
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {"role": "system", "content": "你是一个有帮助的助手。"},
        {"role": "user", "content": "你好！"}
    ]
)

print(response.choices[0].message.content)
```

**流式输出：**

```python
stream = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "讲个笑话"}],
    stream=True
)

for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

**Tool Calling：**

```python
tools = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "获取城市天气",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string"}
            },
            "required": ["city"]
        }
    }
}]

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "北京天气？"}],
    tools=tools
)

if response.choices[0].message.tool_calls:
    tool_call = response.choices[0].message.tool_calls[0]
    print(f"调用函数: {tool_call.function.name}")
    print(f"参数: {tool_call.function.arguments}")
```

**使用自定义 Base URL（兼容 OpenAI 协议的服务）：**

```python
client = OpenAI(
    api_key="your-api-key",
    base_url="https://api.deepseek.com/v1"  # DeepSeek
    # base_url="https://api.moonshot.cn/v1"  # Moonshot
    # base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"  # 通义千问
)
```

### 3.2 Anthropic Python SDK

**安装：**

```bash
pip install anthropic
```

**基础使用：**

```python
from anthropic import Anthropic

client = Anthropic(api_key="sk-ant-xxx")

message = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    system="你是一个有帮助的助手。",
    messages=[
        {"role": "user", "content": "你好！"}
    ]
)

print(message.content[0].text)
```

**流式输出：**

```python
with client.messages.stream(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[{"role": "user", "content": "讲个故事"}]
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
```

**Tool Use：**

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    tools=[{
        "name": "get_weather",
        "description": "获取城市天气",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string"}
            },
            "required": ["city"]
        }
    }],
    messages=[{"role": "user", "content": "北京天气？"}]
)

for block in response.content:
    if block.type == "tool_use":
        print(f"调用工具: {block.name}")
        print(f"参数: {block.input}")
```

### 3.3 TypeScript / Node.js SDK

**OpenAI:**

```bash
npm install openai
```

```typescript
import OpenAI from 'openai';

const client = new OpenAI({
  apiKey: process.env.OPENAI_API_KEY,
});

const response = await client.chat.completions.create({
  model: 'gpt-4o',
  messages: [{ role: 'user', content: 'Hello!' }],
});
```

**Anthropic:**

```bash
npm install @anthropic-ai/sdk
```

```typescript
import Anthropic from '@anthropic-ai/sdk';

const client = new Anthropic({
  apiKey: process.env.ANTHROPIC_API_KEY,
});

const message = await client.messages.create({
  model: 'claude-sonnet-4-20250514',
  max_tokens: 1024,
  messages: [{ role: 'user', content: 'Hello!' }],
});
```

---

## 6. 代码工具配置指南

### 6.1 工具为什么能支持多种协议？

虽然 OpenAI 和 Anthropic 的 API 协议不同，但**主流的代码工具都做了适配**，同时支持两种协议：

```
Claude Code (Anthropic 官方工具)
    │
    ├── ✅ 原生支持：Anthropic 协议 (Claude 系列)
    │
    └── ✅ 兼容支持：OpenAI 协议 (DeepSeek, 通义千问, Moonshot...)
```

**Anthropic 的策略很聪明：**
- 工具层面兼容 OpenAI 协议 → 吸引更多用户
- 协议层面保持独立 → 生态护城河

**结论：用户只需配置 Base URL 和 API Key，就能在同一个工具里切换任意模型。**

### 6.2 工具概览

| 工具 | 协议支持 | 特点 |
|------|----------|------|
| **Cursor** | OpenAI 兼容 | IDE 内置，支持自定义 API |
| **Claude Code** | Anthropic + OpenAI 兼容 | 官方 CLI 工具，支持多种模型 |
| **GitHub Copilot** | OpenAI (私有) | 订阅制，不可换模型 |
| **Aider** | OpenAI + Anthropic | 终端工具，git-aware |
| **Continue.dev** | OpenAI + Anthropic + Ollama | VS Code/JetBrains 插件 |
| **Cline** | OpenAI 兼容 | VS Code 插件 |

### 6.3 Cursor 配置

**Settings → Models → Add Model:**

```yaml
# OpenAI 协议兼容服务
Model Name: deepseek-chat
Base URL: https://api.deepseek.com/v1
API Key: sk-xxx

# 或 Moonshot
Model Name: moonshot-v1-8k
Base URL: https://api.moonshot.cn/v1
API Key: sk-xxx

# 或本地模型 (Ollama)
Model Name: llama3
Base URL: http://localhost:11434/v1
API Key: ollama  # 任意值
```

**配置文件位置：**
- macOS: `~/.cursor/mcp.json` 或项目 `.cursorrules`
- 设置界面: `Cmd + ,` → Models

### 6.4 Claude Code 配置

**安装：**

```bash
npm install -g @anthropic-ai/claude-code
```

**配置 API Key：**

```bash
# 环境变量
export ANTHROPIC_API_KEY="sk-ant-xxx"

# 或交互式登录
claude auth login
```

**使用自定义模型（OpenAI 兼容）：**

```bash
# 设置环境变量指向兼容服务
export ANTHROPIC_BASE_URL="https://your-custom-endpoint.com"
```

**常用命令：**

```bash
claude                    # 启动交互模式
claude "修复这个bug"      # 单次提问
claude --model claude-sonnet-4-20250514  # 指定模型
```

### 6.5 Aider 配置

**安装：**

```bash
pip install aider-chat
```

**使用 OpenAI 协议模型：**

```bash
# DeepSeek
aider --model deepseek/deepseek-chat \
  --api-key deepseek=sk-xxx \
  --base-url https://api.deepseek.com/v1

# Moonshot
aider --model moonshot/moonshot-v1-8k \
  --api-key moonshot=sk-xxx \
  --base-url https://api.moonshot.cn/v1

# 本地 Ollama
aider --model ollama/llama3 \
  --api-key ollama=ollama
```

**使用 Anthropic：**

```bash
export ANTHROPIC_API_KEY=sk-ant-xxx
aider --model claude-sonnet-4-20250514
```

**配置文件 (`~/.aider.conf.yml`)：**

```yaml
model: deepseek/deepseek-chat
api-key: deepseek=sk-xxx
base-url: https://api.deepseek.com/v1
```

### 6.6 Continue.dev 配置

**VS Code 安装：** 搜索 "Continue" 扩展

**配置文件 (`~/.continue/config.json`)：**

```json
{
  "models": [
    {
      "title": "DeepSeek",
      "provider": "openai",
      "model": "deepseek-chat",
      "apiBase": "https://api.deepseek.com/v1",
      "apiKey": "sk-xxx"
    },
    {
      "title": "Claude",
      "provider": "anthropic",
      "model": "claude-sonnet-4-20250514",
      "apiKey": "sk-ant-xxx"
    },
    {
      "title": "Ollama Local",
      "provider": "ollama",
      "model": "llama3"
    }
  ],
  "tabAutocompleteModel": {
    "title": "Tab Autocomplete",
    "provider": "ollama",
    "model": "deepseek-coder:1.3b"
  }
}
```

### 6.7 Cline (VS Code 插件) 配置

1. 安装 VS Code 扩展 "Cline"
2. 点击 Cline 图标 → Settings
3. 选择 API Provider → "OpenAI Compatible"
4. 配置：

```yaml
Base URL: https://api.deepseek.com/v1
API Key: sk-xxx
Model ID: deepseek-chat
```

### 6.8 常见模型提供商 API 对照

| 提供商 | Base URL | 模型示例 |
|--------|----------|----------|
| OpenAI | `https://api.openai.com/v1` | gpt-4o, gpt-4o-mini |
| Anthropic | `https://api.anthropic.com` | claude-sonnet-4-20250514 |
| DeepSeek | `https://api.deepseek.com/v1` | deepseek-chat, deepseek-reasoner |
| Moonshot | `https://api.moonshot.cn/v1` | moonshot-v1-8k, moonshot-v1-32k |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | qwen-turbo, qwen-plus |
| 智谱 | `https://open.bigmodel.cn/api/paas/v4` | glm-4 |
| SiliconFlow | `https://api.siliconflow.cn/v1` | Qwen/Qwen2.5-72B-Instruct |
| OpenRouter | `https://openrouter.ai/api/v1` | (聚合多家模型) |

---

## 7. 最佳实践与注意事项

### 7.1 API Key 安全

```bash
# ✅ 正确：使用环境变量
export OPENAI_API_KEY="sk-xxx"
export ANTHROPIC_API_KEY="sk-ant-xxx"

# ❌ 错误：硬编码在代码中
api_key = "sk-xxx"  # 不要这样做！
```

```python
# ✅ 从环境变量读取
import os
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
```

### 7.2 错误处理

```python
from openai import OpenAI, APIError, RateLimitError, AuthenticationError

client = OpenAI()

try:
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": "Hello"}]
    )
except RateLimitError:
    print("请求过于频繁，请稍后重试")
except AuthenticationError:
    print("API Key 无效")
except APIError as e:
    print(f"API 错误: {e}")
```

### 7.3 Token 计费注意

```python
# 监控 token 使用
response = client.chat.completions.create(...)

print(f"输入 tokens: {response.usage.prompt_tokens}")
print(f"输出 tokens: {response.usage.completion_tokens}")
print(f"总计 tokens: {response.usage.total_tokens}")
```

### 7.4 流式输出的正确处理

```python
# ✅ 正确处理流式响应
full_content = ""
for chunk in stream:
    if chunk.choices[0].delta.content:
        content = chunk.choices[0].delta.content
        full_content += content
        print(content, end="", flush=True)

# 使用完整内容继续处理...
```

### 7.5 模型选择建议

| 场景 | 推荐模型 | 原因 |
|------|----------|------|
| 日常对话 | gpt-4o-mini, deepseek-chat | 性价比高 |
| 复杂推理 | gpt-4o, claude-sonnet-4-20250514 | 能力强 |
| 代码生成 | deepseek-coder, claude-sonnet-4-20250514 | 代码专项 |
| 长文本 | claude-sonnet-4-20250514 (200K) | 上下文长 |
| 本地部署 | ollama + llama3/qwen | 隐私/无网络 |

---

## 附录：快速参考卡片

### OpenAI 请求模板

```bash
curl https://api.openai.com/v1/chat/completions \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

### Anthropic 请求模板

```bash
curl https://api.anthropic.com/v1/messages \
  -H "x-api-key: $ANTHROPIC_API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "claude-sonnet-4-20250514",
    "max_tokens": 1024,
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

---

**文档版本:** 2026-03-12
**作者:** 贾维斯 (JARVIS)
**用途:** 技术分享材料
