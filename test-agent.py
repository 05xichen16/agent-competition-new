import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


SIM_BASE_URL = os.getenv("SIM_BASE_URL", "http://7.225.29.223:8080")
AGENT_USER_ID = os.getenv("AGENT_USER_ID", "")
TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "20"))
MODEL_TIMEOUT = float(os.getenv("MODEL_TIMEOUT", "30"))
MAX_TOOL_STEPS = int(os.getenv("MAX_TOOL_STEPS", "4"))
DEFAULT_PLATFORM = "安居客"
PLATFORMS = ["链家", "安居客", "58同城"]

logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("test-agent")


class ChatRequest(BaseModel):
    model_ip: str
    session_id: str
    message: str


@dataclass
class ToolResult:
    name: str
    success: bool
    output: str

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "success": self.success, "output": self.output}


@dataclass
class SessionState:
    initialized: bool = False
    platform: Optional[str] = None
    history: List[Dict[str, str]] = field(default_factory=list)
    last_house_ids: List[str] = field(default_factory=list)


def parse_platform(text: str) -> Optional[str]:
    for platform in PLATFORMS:
        if platform in text:
            return platform
    return None


def _safe_json_loads(text: str) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return None


def _extract_house_ids(items: List[Dict[str, Any]], limit: int = 5) -> List[str]:
    out: List[str] = []
    for item in items:
        house_id = item.get("house_id")
        if not house_id:
            continue
        out.append(str(house_id))
        if len(out) >= limit:
            break
    return out


def _stringify_output(payload: Any, max_len: int = 800) -> str:
    if isinstance(payload, str):
        return payload[:max_len]
    return json.dumps(payload, ensure_ascii=False)[:max_len]


class ModelClient:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.trust_env = False

    def chat(
        self,
        model_ip: str,
        session_id: str,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        url = f"http://{model_ip}:8888/v1/chat/completions"
        payload: Dict[str, Any] = {"model": "", "messages": messages, "stream": False}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        headers = {"Content-Type": "application/json", "Session-ID": session_id}
        resp = self.session.post(url, headers=headers, json=payload, timeout=MODEL_TIMEOUT)
        resp.raise_for_status()
        return resp.json()


class SimulatorClient:
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id
        self.session = requests.Session()
        self.session.trust_env = False

    @property
    def house_headers(self) -> Dict[str, str]:
        return {"X-User-ID": self.user_id}

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        with_user: bool = True,
    ) -> Dict[str, Any]:
        url = f"{SIM_BASE_URL}{path}"
        headers = self.house_headers if with_user else {}
        resp = self.session.request(method, url, params=params, headers=headers, timeout=TIMEOUT)
        if resp.status_code != 200:
            raise RuntimeError(f"仿真服务HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"仿真服务返回异常: {json.dumps(data, ensure_ascii=False)[:300]}")
        return data

    def init_houses(self) -> Dict[str, Any]:
        return self._request("POST", "/api/houses/init", with_user=True)

    def search_houses(self, params: Dict[str, Any]) -> Dict[str, Any]:
        q = {k: v for k, v in params.items() if v is not None and str(v) != ""}
        q.setdefault("page", 1)
        q.setdefault("page_size", 200)
        return self._request("GET", "/api/houses/by_platform", params=q, with_user=True)

    def get_house_detail(self, house_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/houses/{house_id}", with_user=True)

    def get_house_listings(self, house_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/houses/listings/{house_id}", with_user=True)

    def get_houses_by_community(self, params: Dict[str, Any]) -> Dict[str, Any]:
        q = {k: v for k, v in params.items() if v is not None and str(v) != ""}
        q.setdefault("page", 1)
        q.setdefault("page_size", 200)
        return self._request("GET", "/api/houses/by_community", params=q, with_user=True)

    def get_houses_near_landmark(self, params: Dict[str, Any]) -> Dict[str, Any]:
        q = {k: v for k, v in params.items() if v is not None and str(v) != ""}
        q.setdefault("page", 1)
        q.setdefault("page_size", 200)
        return self._request("GET", "/api/houses/nearby", params=q, with_user=True)

    def get_nearby_landmarks(self, params: Dict[str, Any]) -> Dict[str, Any]:
        q = {k: v for k, v in params.items() if v is not None and str(v) != ""}
        return self._request("GET", "/api/houses/nearby_landmarks", params=q, with_user=True)

    def search_landmarks(self, params: Dict[str, Any]) -> Dict[str, Any]:
        q = {k: v for k, v in params.items() if v is not None and str(v) != ""}
        return self._request("GET", "/api/landmarks/search", params=q, with_user=False)

    def rent_house(self, house_id: str, listing_platform: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/houses/{house_id}/rent",
            params={"listing_platform": listing_platform},
            with_user=True,
        )

    def terminate_rental(self, house_id: str, listing_platform: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/houses/{house_id}/terminate",
            params={"listing_platform": listing_platform},
            with_user=True,
        )

    def offline_house(self, house_id: str, listing_platform: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/houses/{house_id}/offline",
            params={"listing_platform": listing_platform},
            with_user=True,
        )


TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_houses",
            "description": "按条件筛选房源。参数支持 district/area/min_price/max_price/bedrooms/rental_type/decoration/orientation/elevator/min_area/max_area/subway_line/max_subway_dist/subway_station/utilities_type/available_from_before/commute_to_xierqi_max/sort_by/sort_order/listing_platform/page/page_size。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_house_detail",
            "description": "通过 house_id 查询房源详情。",
            "parameters": {
                "type": "object",
                "properties": {"house_id": {"type": "string"}},
                "required": ["house_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_house_listings",
            "description": "通过 house_id 查询该房源在多平台挂牌信息。",
            "parameters": {
                "type": "object",
                "properties": {"house_id": {"type": "string"}},
                "required": ["house_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_houses_by_community",
            "description": "按小区名查询可租房源，必填 community。",
            "parameters": {
                "type": "object",
                "properties": {
                    "community": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": PLATFORMS},
                    "page": {"type": "integer"},
                    "page_size": {"type": "integer"},
                },
                "required": ["community"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_landmarks",
            "description": "按关键词搜索地标，必填 q，可选 category、district。",
            "parameters": {
                "type": "object",
                "properties": {
                    "q": {"type": "string"},
                    "category": {"type": "string"},
                    "district": {"type": "string"},
                },
                "required": ["q"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_houses_near_landmark",
            "description": "按 landmark_id 查询附近房源，可选 max_distance/listing_platform/page/page_size。",
            "parameters": {
                "type": "object",
                "properties": {
                    "landmark_id": {"type": "string"},
                    "max_distance": {"type": "number"},
                    "listing_platform": {"type": "string", "enum": PLATFORMS},
                    "page": {"type": "integer"},
                    "page_size": {"type": "integer"},
                },
                "required": ["landmark_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_nearby_landmarks",
            "description": "按小区查询周边地标，必填 community，可选 type=shopping/park、max_distance_m。",
            "parameters": {
                "type": "object",
                "properties": {
                    "community": {"type": "string"},
                    "type": {"type": "string"},
                    "max_distance_m": {"type": "number"},
                },
                "required": ["community"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rent_house",
            "description": "租房操作，必填 house_id，可选 listing_platform。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": PLATFORMS},
                },
                "required": ["house_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "terminate_rental",
            "description": "退租操作，必填 house_id，可选 listing_platform。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": PLATFORMS},
                },
                "required": ["house_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "offline_house",
            "description": "下架操作，必填 house_id，可选 listing_platform。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": PLATFORMS},
                },
                "required": ["house_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reset_houses",
            "description": "重置当前会话房源数据。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def build_system_prompt(platform: Optional[str], last_house_ids: List[str]) -> str:
    return (
        "你是租房比赛Agent。你必须只基于工具返回结果回答，不得编造。\n"
        "规则：\n"
        "1) 需要数据时必须调用工具。\n"
        "2) 涉及租房/退租/下架必须调用对应工具才算完成。\n"
        "3) 房源查询完成后，你的最终输出必须是JSON对象字符串，格式为"
        '{"message":"给用户的说明","houses":["HF_1","HF_2"]}，最多5个house_id。\n'
        "4) 非房源查询场景输出自然语言文本。\n"
        "5) 若用户未指定平台，查询默认安居客；操作默认安居客。\n"
        f"当前默认平台: {platform or DEFAULT_PLATFORM}；最近候选房源: {last_house_ids[:5]}。"
    )


def execute_tool(
    client: SimulatorClient,
    state: SessionState,
    tool_name: str,
    args: Dict[str, Any],
) -> Tuple[Dict[str, Any], Optional[List[str]], bool]:
    query_related = False
    house_ids: Optional[List[str]] = None

    if tool_name == "search_houses":
        if not args.get("listing_platform") and state.platform:
            args["listing_platform"] = state.platform
        resp = client.search_houses(args)
        items = ((resp.get("data") or {}).get("items")) or []
        house_ids = _extract_house_ids(items, limit=5)
        query_related = True
        return resp, house_ids, query_related

    if tool_name == "get_house_detail":
        return client.get_house_detail(str(args["house_id"])), None, query_related

    if tool_name == "get_house_listings":
        return client.get_house_listings(str(args["house_id"])), None, query_related

    if tool_name == "get_houses_by_community":
        if not args.get("listing_platform") and state.platform:
            args["listing_platform"] = state.platform
        resp = client.get_houses_by_community(args)
        items = ((resp.get("data") or {}).get("items")) or []
        house_ids = _extract_house_ids(items, limit=5)
        query_related = True
        return resp, house_ids, query_related

    if tool_name == "search_landmarks":
        return client.search_landmarks(args), None, query_related

    if tool_name == "get_houses_near_landmark":
        if not args.get("listing_platform") and state.platform:
            args["listing_platform"] = state.platform
        resp = client.get_houses_near_landmark(args)
        items = ((resp.get("data") or {}).get("items")) or []
        house_ids = _extract_house_ids(items, limit=5)
        query_related = True
        return resp, house_ids, query_related

    if tool_name == "get_nearby_landmarks":
        return client.get_nearby_landmarks(args), None, query_related

    if tool_name == "rent_house":
        platform = str(args.get("listing_platform") or state.platform or DEFAULT_PLATFORM)
        return client.rent_house(str(args["house_id"]), platform), None, query_related

    if tool_name == "terminate_rental":
        platform = str(args.get("listing_platform") or state.platform or DEFAULT_PLATFORM)
        return client.terminate_rental(str(args["house_id"]), platform), None, query_related

    if tool_name == "offline_house":
        platform = str(args.get("listing_platform") or state.platform or DEFAULT_PLATFORM)
        return client.offline_house(str(args["house_id"]), platform), None, query_related

    if tool_name == "reset_houses":
        return client.init_houses(), None, query_related

    raise RuntimeError(f"未知工具: {tool_name}")


def build_app() -> FastAPI:
    app = FastAPI(title="test-agent")
    sessions: Dict[str, SessionState] = {}
    model_client = ModelClient()

    @app.post("/api/v1/chat")
    def chat(req: ChatRequest) -> Dict[str, Any]:
        started = time.time()
        tool_results: List[ToolResult] = []

        if not AGENT_USER_ID:
            raise HTTPException(status_code=500, detail="缺少环境变量 AGENT_USER_ID")

        state = sessions.setdefault(req.session_id, SessionState())
        message = req.message.strip()
        if not message:
            raise HTTPException(status_code=400, detail="message 不能为空")

        platform = parse_platform(message)
        if platform:
            state.platform = platform

        client = SimulatorClient(AGENT_USER_ID)
        if not state.initialized:
            try:
                init_resp = client.init_houses()
                state.initialized = True
                tool_results.append(ToolResult("api.houses.init", True, _stringify_output(init_resp)))
            except Exception as exc:
                tool_results.append(ToolResult("api.houses.init", False, str(exc)))

        query_houses_detected = False
        turn_house_ids: List[str] = []
        status = "success"
        response_text = "请告诉我你的租房需求。"

        try:
            messages: List[Dict[str, Any]] = [
                {"role": "system", "content": build_system_prompt(state.platform, state.last_house_ids)},
                *state.history[-8:],
                {"role": "user", "content": message},
            ]

            for _ in range(MAX_TOOL_STEPS):
                model_resp = model_client.chat(req.model_ip, req.session_id, messages, tools=TOOLS)
                assistant_msg = ((model_resp.get("choices") or [{}])[0].get("message")) or {}
                tool_calls = assistant_msg.get("tool_calls") or []

                if not tool_calls:
                    response_text = (assistant_msg.get("content") or "").strip() or response_text
                    break

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant_msg.get("content") or "",
                        "tool_calls": tool_calls,
                    }
                )

                for call in tool_calls:
                    fn = ((call or {}).get("function")) or {}
                    name = fn.get("name")
                    args = _safe_json_loads(fn.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        args = {}
                    try:
                        output, house_ids, is_query_tool = execute_tool(client, state, str(name), args)
                        if is_query_tool:
                            query_houses_detected = True
                        if house_ids:
                            turn_house_ids = house_ids
                            state.last_house_ids = house_ids
                        tool_results.append(ToolResult(f"tool.{name}", True, _stringify_output(output)))
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.get("id", ""),
                                "name": str(name),
                                "content": json.dumps(output, ensure_ascii=False),
                            }
                        )
                    except Exception as exc:
                        tool_results.append(ToolResult(f"tool.{name}", False, str(exc)))
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.get("id", ""),
                                "name": str(name),
                                "content": json.dumps({"error": str(exc)}, ensure_ascii=False),
                            }
                        )

            parsed = _safe_json_loads(response_text)
            if query_houses_detected:
                if isinstance(parsed, dict) and isinstance(parsed.get("houses"), list):
                    houses = [str(x) for x in parsed.get("houses", []) if str(x)]
                    if not houses and turn_house_ids:
                        houses = turn_house_ids
                    response_text = json.dumps(
                        {"message": str(parsed.get("message") or "已为您完成筛选。"), "houses": houses[:5]},
                        ensure_ascii=False,
                    )
                else:
                    response_text = json.dumps(
                        {
                            "message": response_text or f"为您找到 {len(turn_house_ids)} 套候选房源。",
                            "houses": turn_house_ids[:5],
                        },
                        ensure_ascii=False,
                    )

        except Exception as exc:
            status = "error"
            response_text = f"处理失败：{exc}"
            tool_results.append(ToolResult("agent", False, str(exc)))
            logger.exception("chat_error session_id=%s", req.session_id)

        state.history.append({"role": "user", "content": message})
        state.history.append({"role": "assistant", "content": response_text})
        state.history = state.history[-12:]

        duration_ms = int((time.time() - started) * 1000)
        return {
            "session_id": req.session_id,
            "response": response_text,
            "status": status,
            "tool_results": [x.to_dict() for x in tool_results],
            "timestamp": int(time.time()),
            "duration_ms": duration_ms,
        }

    return app


app = build_app()

