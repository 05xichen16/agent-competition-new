# 技术分享演讲稿
## OpenAI / Anthropic 协议讲解与 SDK 使用、代码工具配置

---

大家好，今天我要分享的主题是**大模型 API 协议与代码工具配置**。

我会从四个方面来讲：
1. **协议与架构**：协议是什么，跟模型有什么关系
2. **OpenAI 和 Anthropic 协议的区别**
3. **协议兼容性**：哪些厂商兼容什么协议
4. **代码工具配置**：怎么在各种工具里配置自己买的模型

---

## 第一部分：协议与架构

### 1.1 先搞清楚一个概念

很多人会混淆**协议**和**模型**，觉得协议就是模型的一部分。其实不是的。

**协议是 API 服务层的接口规范**，它定义的是：
- 请求长什么样
- 响应长什么样
- 端点路径是什么

**协议跟模型本身没关系。** 同一个模型可以通过不同的协议暴露 API。

### 1.2 架构分层

我画了一个图帮助理解：

```
用户 / SDK（我们的代码）
    ↓ HTTP 请求（OpenAI 协议格式）
API 服务层（协议层）
    ↓ 内部调用
模型层（神经网络）
```

**API 服务层**做了这些事：
1. 接收请求，解析协议格式
2. 验证 API Key
3. 把 messages 转成模型能懂的 token
4. 调用模型推理
5. 把模型输出的 token 转成协议格式的响应
6. 返回给用户

**模型层**只关心一件事：输入 token，输出 token。它根本不知道什么 OpenAI 协议、Anthropic 协议。

### 1.3 为什么有协议兼容？

DeepSeek 的 API 服务层设计是这样的：

> "我的模型很厉害，但为了让用户方便，我让 API 服务层兼容 OpenAI 协议，这样用户不用改代码就能用。"

所以 DeepSeek 模型 + OpenAI 协议 API，完全可行。

---

## 第二部分：OpenAI API 协议

### 2.1 基本请求格式

OpenAI 最核心的接口是 **Chat Completions API**，请求格式非常简单：

```json
{
  "model": "gpt-4o",
  "messages": [
    {"role": "system", "content": "你是一个有帮助的助手"},
    {"role": "user", "content": "你好"}
  ],
  "temperature": 0.7,
  "max_tokens": 1024
}
```

这里有几个关键字段：

- **model**：模型名称，比如 gpt-4o、gpt-4o-mini
- **messages**：对话历史，是一个数组
- **temperature**：控制随机性，0-2 之间，越高越随机
- **max_tokens**：最大输出长度

### 2.2 Messages 的结构

Messages 是一个数组，每条消息有三个可能的 role：

1. **system**：系统提示词，定义 AI 的行为
2. **user**：用户说的话
3. **assistant**：AI 的回复

一个完整的对话可能是这样的：

```json
[
  {"role": "system", "content": "你是一个代码助手"},
  {"role": "user", "content": "帮我写个排序算法"},
  {"role": "assistant", "content": "好的，这是冒泡排序..."},
  {"role": "user", "content": "能优化一下吗？"}
]
```

### 2.3 流式输出

如果内容很长，我们通常会用**流式输出**，也就是 SSE（Server-Sent Events）。

请求时加一个参数：`"stream": true`

服务端会返回一连串的 data 块，用户能看到内容一个字一个字地出现。

### 2.4 Function Calling / Tool Use

OpenAI 还支持**工具调用**，让模型能够调用外部函数。

我们定义一个工具，比如获取天气。当用户问"北京天气怎么样"时，模型会返回一个 tool_call，告诉我们应该调用什么函数、传什么参数。

我们的代码收到后，去调用真正的天气 API，然后把结果返回给模型，模型再组织成自然语言回复用户。

---

## 第三部分：Anthropic API 协议

### 3.1 与 OpenAI 的主要区别

Anthropic 的协议有几个显著差异：

**第一，系统提示词是独立字段**

OpenAI 把系统提示词放在 messages 数组里：`{"role": "system", "content": "..."}`

Anthropic 把它单独拿出来：
```json
{
  "system": "你是一个有帮助的助手",
  "messages": [...]
}
```

**第二，max_tokens 是必填的**

OpenAI 的 max_tokens 是可选的，Anthropic 必须填，不填会报错。

**第三，多模态内容格式不同**

OpenAI 用 `image_url` 类型，Anthropic 用 `image` content block。

**第四，工具调用的格式不同**

OpenAI 返回 `tool_calls` 数组，Anthropic 返回 `tool_use` content block。

### 3.2 对比表格

| 特性 | OpenAI | Anthropic |
|------|--------|-----------|
| 系统提示词 | messages 中的 system role | 独立 system 字段 |
| max_tokens | 可选 | **必填** |
| 多模态 | image_url | image content block |
| 工具调用 | tool_calls 数组 | tool_use content block |

---

## 第四部分：协议兼容性

### 4.1 OpenAI 协议是事实标准

**绝大多数模型供应商都兼容 OpenAI 协议：**

| 供应商 | 兼容情况 |
|--------|----------|
| DeepSeek | ✅ 完全兼容 |
| Moonshot (Kimi) | ✅ 完全兼容 |
| 通义千问 | ✅ 兼容模式 |
| 智谱 GLM | ✅ 完全兼容 |
| 百川、MiniMax | ✅ 完全兼容 |
| Ollama (本地) | ✅ 完全兼容 |

**结论：学会了 OpenAI 协议，就能用 90% 以上的模型服务。**

### 4.2 Anthropic 协议基本只有自己在用

Anthropic 协议目前只有 Anthropic 官方使用，其他厂商几乎都不支持。

### 4.3 图示总结

```
         OpenAI 协议（事实标准）
              ↓
    DeepSeek、通义千问、Moonshot...
         全部兼容，换个 base_url 就能用


         Anthropic 协议
              ↓
         Anthropic（Claude）
         独立协议，需要单独 SDK
```

---

## 第五部分：SDK 使用

### 5.1 OpenAI Python SDK

安装很简单：`pip install openai`

基础使用：

```python
from openai import OpenAI

client = OpenAI(api_key="sk-xxx")

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "你好"}]
)

print(response.choices[0].message.content)
```

**重点来了**：如果你想用 DeepSeek、通义千问这些兼容 OpenAI 协议的模型，只需要改 base_url：

```python
client = OpenAI(
    api_key="your-key",
    base_url="https://api.deepseek.com/v1"
)
```

其他代码完全不用改！

### 5.2 Anthropic Python SDK

安装：`pip install anthropic`

使用：

```python
from anthropic import Anthropic

client = Anthropic(api_key="sk-ant-xxx")

message = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,  # 必填！
    system="你是一个有帮助的助手",
    messages=[{"role": "user", "content": "你好"}]
)

print(message.content[0].text)
```

注意这里取内容的方式也不一样：`message.content[0].text`，因为 Anthropic 的 content 是一个数组。

---

## 第六部分：代码工具配置

### 6.1 工具为什么能支持多种协议？

虽然 OpenAI 和 Anthropic 的 API 协议不同，但**主流的代码工具都做了适配**，同时支持两种协议。

比如 Claude Code 是 Anthropic 官方工具，但它也支持 OpenAI 协议：

```
Claude Code
    ├── ✅ 原生支持：Anthropic 协议
    └── ✅ 兼容支持：OpenAI 协议
```

**用户只需配置 Base URL 和 API Key，就能在同一个工具里切换任意模型。**

### 6.2 工具概览

| 工具 | 协议支持 | 特点 |
|------|----------|------|
| Cursor | OpenAI 兼容 | IDE 内置，最流行 |
| Claude Code | Anthropic + OpenAI 兼容 | 官方 CLI 工具 |
| Aider | OpenAI + Anthropic | 终端工具，git-aware |
| Continue.dev | OpenAI + Anthropic + Ollama | VS Code/JetBrains 插件 |

### 6.3 Cursor 配置

Settings → Models → Add Model:

```yaml
# DeepSeek
Model Name: deepseek-chat
Base URL: https://api.deepseek.com/v1
API Key: sk-xxx

# 本地 Ollama
Model Name: llama3
Base URL: http://localhost:11434/v1
API Key: ollama
```

### 6.4 Claude Code 配置

```bash
npm install -g @anthropic-ai/claude-code
export ANTHROPIC_API_KEY="sk-ant-xxx"
claude
```

也可以配置 OpenAI 兼容的服务：

```bash
export ANTHROPIC_BASE_URL="https://api.deepseek.com"
export ANTHROPIC_API_KEY="sk-xxx"
```

### 6.5 Aider 配置

```bash
pip install aider-chat

# DeepSeek
aider --model deepseek/deepseek-chat \
  --api-key deepseek=sk-xxx \
  --base-url https://api.deepseek.com/v1

# Anthropic
export ANTHROPIC_API_KEY=sk-ant-xxx
aider --model claude-sonnet-4-20250514
```

### 6.6 常见模型提供商 API 地址

| 提供商 | Base URL |
|--------|----------|
| OpenAI | api.openai.com/v1 |
| Anthropic | api.anthropic.com |
| DeepSeek | api.deepseek.com/v1 |
| Moonshot | api.moonshot.cn/v1 |
| 通义千问 | dashscope.aliyuncs.com/compatible-mode/v1 |
| OpenRouter | openrouter.ai/api/v1 |

---

## 第七部分：最佳实践

### 7.1 API Key 安全

**永远不要把 API Key 硬编码在代码里！**

正确做法是用环境变量：

```bash
export OPENAI_API_KEY="sk-xxx"
export ANTHROPIC_API_KEY="sk-ant-xxx"
```

### 7.2 错误处理

调用 API 一定要处理错误：

```python
from openai import RateLimitError, AuthenticationError

try:
    response = client.chat.completions.create(...)
except RateLimitError:
    print("请求太频繁，等一下再试")
except AuthenticationError:
    print("API Key 有问题")
```

### 7.3 模型选择

不同场景选不同模型：

- **日常对话**：gpt-4o-mini 或 deepseek-chat，便宜够用
- **复杂推理**：gpt-4o 或 claude-sonnet-4-20250514，能力强
- **代码生成**：deepseek-coder 或 claude-sonnet-4-20250514
- **长文本处理**：claude-sonnet-4-20250514，支持 200K 上下文

---

## 总结

今天我们讲了：

1. **协议 ≠ 模型**：协议是 API 服务层的接口规范，跟模型本身无关
2. **架构分层**：用户 → API 服务层（协议）→ 模型层（推理）
3. **OpenAI 协议**是事实标准，大部分国产模型都兼容
4. **Anthropic 协议**有几个关键差异：系统提示词独立、max_tokens 必填
5. **工具层面**主流工具都做了适配，用户只需配置三个东西：Base URL、API Key、Model Name

掌握了这些，你就可以在任何工具里使用任何兼容的大模型了。

谢谢大家！有问题可以随时问我。

---

**附：预计演讲时长 20-25 分钟**
