# Agent 比赛实现（Python）

## 启动

```bash
cd /Users/jiayu/workspace/code-x-workspace/agent-competition-new
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export AGENT_USER_ID=你的比赛工号
# 可选：export SIM_BASE_URL=http://7.225.29.223:8080
uvicorn main:app --host 0.0.0.0 --port 8191
```

## 接口
- `POST /api/v1/chat`

## 设计要点
- 默认平台：未指定平台时不传 `listing_platform` 查询（服务端默认为安居客），执行租/退/下架时默认 `安居客`。
- 默认顺序：除非用户显式要求排序，否则按 API 返回顺序输出房源 `houses`。
- 防幻觉：只使用仿真 API 返回数据进行回答。
- 多轮上下文：按 `session_id` 保留筛选条件、最近结果、指代房源。
- 新会话初始化：首次请求自动调用 `/api/houses/init`。

## 返回约束
- 房源查询类：`response` 返回 JSON 字符串，格式：
  - `{"message":"...","houses":["HF_1","HF_2"]}`
- 其它场景：返回自然语言文本。
