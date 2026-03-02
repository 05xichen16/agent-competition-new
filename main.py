import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


DISTRICTS = ["海淀", "朝阳", "通州", "昌平", "大兴", "房山", "西城", "丰台", "顺义", "东城"]
PLATFORMS = ["链家", "安居客", "58同城"]
DEFAULT_PLATFORM = "安居客"
SIM_BASE_URL = os.getenv("SIM_BASE_URL", "http://7.225.29.223:8080")
AGENT_USER_ID = os.getenv("AGENT_USER_ID", "")
TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "20"))


class ChatRequest(BaseModel):
    model_ip: str
    session_id: str
    message: str


class SessionState:
    def __init__(self) -> None:
        self.initialized = False
        self.platform: Optional[str] = None
        self.filters: Dict[str, Any] = {}
        self.last_all_results: List[Dict[str, Any]] = []
        self.last_results: List[Dict[str, Any]] = []
        self.last_house_id: Optional[str] = None
        self.first_house_id: Optional[str] = None
        self.last_community: Optional[str] = None


@dataclass
class ToolResult:
    name: str
    success: bool
    output: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "success": self.success,
            "output": self.output,
        }


class SimulatorClient:
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.session = requests.Session()
        # Bypass local proxy env to keep simulator calls deterministic.
        self.session.trust_env = False

    @property
    def house_headers(self) -> Dict[str, str]:
        return {"X-User-ID": self.user_id} if self.user_id else {}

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
        try:
            resp = self.session.request(method, url, params=params, headers=headers, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise RuntimeError(f"仿真服务调用失败: {exc}") from exc

        if resp.status_code != 200:
            raise RuntimeError(f"仿真服务HTTP {resp.status_code}: {resp.text[:500]}")

        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"仿真服务返回异常: {json.dumps(data, ensure_ascii=False)[:500]}")
        return data

    def init_houses(self) -> Dict[str, Any]:
        return self._request("POST", "/api/houses/init", params=None, with_user=True)

    def list_houses(self, filters: Dict[str, Any], platform: Optional[str]) -> Dict[str, Any]:
        params = dict(filters)
        params["page"] = 1
        params["page_size"] = 10000
        if platform:
            params["listing_platform"] = platform
        return self._request("GET", "/api/houses/by_platform", params=params, with_user=True)

    def list_houses_by_community(self, community: str, platform: Optional[str]) -> Dict[str, Any]:
        params: Dict[str, Any] = {"community": community, "page": 1, "page_size": 10000}
        if platform:
            params["listing_platform"] = platform
        return self._request("GET", "/api/houses/by_community", params=params, with_user=True)

    def house_detail(self, house_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/houses/{house_id}", with_user=True)

    def house_listings(self, house_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/houses/listings/{house_id}", with_user=True)

    def search_landmark(self, q: str, district: Optional[str] = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {"q": q}
        if district:
            params["district"] = district
        return self._request("GET", "/api/landmarks/search", params=params, with_user=False)

    def houses_nearby_landmark(self, landmark_id: str, max_distance: Optional[int], platform: Optional[str]) -> Dict[str, Any]:
        params: Dict[str, Any] = {"landmark_id": landmark_id, "page": 1, "page_size": 10000}
        if max_distance is not None:
            params["max_distance"] = max_distance
        if platform:
            params["listing_platform"] = platform
        return self._request("GET", "/api/houses/nearby", params=params, with_user=True)

    def nearby_landmarks(self, community: str, lm_type: Optional[str]) -> Dict[str, Any]:
        params: Dict[str, Any] = {"community": community}
        if lm_type:
            params["type"] = lm_type
        return self._request("GET", "/api/houses/nearby_landmarks", params=params, with_user=True)

    def rent(self, house_id: str, platform: str) -> Dict[str, Any]:
        return self._request(
            "POST", f"/api/houses/{house_id}/rent", params={"listing_platform": platform}, with_user=True
        )

    def terminate(self, house_id: str, platform: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/houses/{house_id}/terminate",
            params={"listing_platform": platform},
            with_user=True,
        )

    def offline(self, house_id: str, platform: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/houses/{house_id}/offline",
            params={"listing_platform": platform},
            with_user=True,
        )


def parse_platform(text: str) -> Optional[str]:
    for p in PLATFORMS:
        if p in text:
            return p
    return None


def parse_district(text: str) -> Optional[str]:
    for d in DISTRICTS:
        if d in text:
            return d
    return None


def parse_area(text: str) -> Optional[str]:
    area_patterns = [
        r"在([\u4e00-\u9fffA-Za-z0-9]+)租",
        r"换([\u4e00-\u9fffA-Za-z0-9]+)区",
        r"([\u4e00-\u9fffA-Za-z0-9]+)附近",
    ]
    for pattern in area_patterns:
        m = re.search(pattern, text)
        if m:
            token = m.group(1)
            if token not in DISTRICTS and token not in ["地铁", "公司", "房子", "房源"]:
                return token
    if "望京" in text:
        return "望京"
    if "西二旗" in text:
        return "西二旗"
    return None


def parse_bedrooms(text: str) -> Optional[str]:
    mapping = {
        "一居": "1",
        "两居": "2",
        "二居": "2",
        "三居": "3",
        "四居": "4",
    }
    for k, v in mapping.items():
        if k in text:
            return v
    m = re.search(r"(\d)居", text)
    if m:
        return m.group(1)
    return None


def parse_price(text: str) -> Tuple[Optional[int], Optional[int]]:
    min_price = None
    max_price = None
    m = re.search(r"预算\s*(\d{3,6})", text)
    if m:
        max_price = int(m.group(1))
    m = re.search(r"(\d{3,6})\s*以内", text)
    if m:
        max_price = int(m.group(1))
    m = re.search(r"不超过\s*(\d{3,6})", text)
    if m:
        max_price = int(m.group(1))
    m = re.search(r"最低\s*(\d{3,6})", text)
    if m:
        min_price = int(m.group(1))
    m = re.search(r"(\d{3,6})\s*以上", text)
    if m and "平" not in text and "㎡" not in text and "m2" not in text:
        min_price = int(m.group(1))
    return min_price, max_price


def parse_min_area(text: str) -> Optional[int]:
    m = re.search(r"(\d{2,4})\s*(?:平|平米|㎡|m2)\s*(?:以上|起)", text)
    if m:
        return int(m.group(1))
    m = re.search(r"面积\s*(\d{2,4})\s*(?:平|平米|㎡|m2)?\s*(?:以上|起)", text)
    if m:
        return int(m.group(1))
    return None


def parse_max_area(text: str) -> Optional[int]:
    m = re.search(r"面积\s*(\d{2,4})\s*(?:平|平米|㎡|m2)?\s*(?:以内|以下|不超过)", text)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{2,4})\s*(?:平|平米|㎡|m2)\s*(?:以内|以下|不超过)", text)
    if m:
        return int(m.group(1))
    return None


def parse_commute(text: str) -> Optional[int]:
    m = re.search(r"(?:通勤|西二旗).{0,8}?(\d{1,3})\s*分钟(?:以内|内|以下)?", text)
    if m:
        return int(m.group(1))
    return None


def parse_subway_station(text: str) -> Optional[str]:
    m = re.search(r"([^\s，。；]{1,20}?站)", text)
    if m:
        return m.group(1)
    return None


def parse_subway_line(text: str) -> Optional[str]:
    m = re.search(r"(\d{1,2}号线|昌平线|机场线|八通线|房山线|亦庄线)", text)
    if m:
        return m.group(1)
    return None


def parse_landmark_nearby_keyword(text: str) -> Optional[str]:
    m = re.search(r"([^\s，。；]{1,24}?)(?:附近|周边).{0,8}?(?:房|租|房源)", text)
    if not m:
        return None
    token = m.group(1)
    if token in DISTRICTS or token in ["地铁", "公司", "小区", "房源"]:
        return None
    return token


def parse_community_from_message(text: str, state: SessionState) -> Optional[str]:
    if state.last_community and state.last_community in text:
        return state.last_community
    for item in state.last_all_results:
        community = item.get("community")
        if community and community in text:
            return community
    m = re.search(r"([^\s，。；]{1,24}?小区)", text)
    if m:
        return m.group(1)
    return state.last_community


def wants_listing_compare(text: str) -> bool:
    trigger = any(k in text for k in ["比价", "挂牌", "各平台", "平台对比", "跨平台"])
    has_house = bool(re.search(r"HF_\d+", text)) or any(k in text for k in ["这套", "那套", "它"])
    return trigger or (has_house and "平台" in text)


def wants_nearby_facilities(text: str) -> Optional[str]:
    if any(k in text for k in ["商场", "超市", "商超", "购物"]):
        return "shopping"
    if "公园" in text:
        return "park"
    return None


def parse_sort(text: str) -> Tuple[Optional[str], Optional[str]]:
    if "最便宜" in text or "按价格" in text or "价格从低到高" in text:
        return "price", "asc"
    if "价格从高到低" in text:
        return "price", "desc"
    if "面积从大到小" in text:
        return "area", "desc"
    if "面积从小到大" in text:
        return "area", "asc"
    if "离地铁最近" in text or "地铁距离最近" in text:
        return "subway", "asc"
    return None, None


def parse_filters(text: str, prev: Dict[str, Any]) -> Dict[str, Any]:
    filters = dict(prev)

    district = parse_district(text)
    if district:
        filters["district"] = district

    area = parse_area(text)
    if area:
        filters["area"] = area

    bedrooms = parse_bedrooms(text)
    if bedrooms:
        filters["bedrooms"] = bedrooms

    min_price, max_price = parse_price(text)
    if min_price is not None:
        filters["min_price"] = min_price
    if max_price is not None:
        filters["max_price"] = max_price

    min_area = parse_min_area(text)
    if min_area is not None:
        filters["min_area"] = min_area
    max_area = parse_max_area(text)
    if max_area is not None:
        filters["max_area"] = max_area

    if "合租" in text:
        filters["rental_type"] = "合租"
    if "整租" in text:
        filters["rental_type"] = "整租"

    if "精装" in text:
        filters["decoration"] = "精装"
    elif "简装" in text:
        filters["decoration"] = "简装"

    if "朝南" in text:
        filters["orientation"] = "朝南"

    if "有电梯" in text or "电梯房" in text:
        filters["elevator"] = "true"
    if "不要电梯" in text or "无电梯" in text:
        filters["elevator"] = "false"

    if "近地铁" in text:
        filters["max_subway_dist"] = 800
    if "地铁可达" in text:
        filters["max_subway_dist"] = 1000

    if "民水民电" in text:
        filters["utilities_type"] = "民水民电"

    subway_station = parse_subway_station(text)
    if subway_station:
        filters["subway_station"] = subway_station
    subway_line = parse_subway_line(text)
    if subway_line:
        filters["subway_line"] = subway_line
    commute_max = parse_commute(text)
    if commute_max is not None:
        filters["commute_to_xierqi_max"] = commute_max

    sort_by, sort_order = parse_sort(text)
    if sort_by and sort_order:
        filters["sort_by"] = sort_by
        filters["sort_order"] = sort_order
    else:
        filters.pop("sort_by", None)
        filters.pop("sort_order", None)

    # 用户主动放宽预算场景
    if "放宽" in text and max_price is not None:
        filters["max_price"] = max_price

    # 切换区域时，尽量避免上轮商圈与新区域冲突
    if district and "area" in filters and filters["area"] in DISTRICTS:
        filters.pop("area", None)

    return filters


def is_search_query(text: str) -> bool:
    keywords = ["找", "查询", "筛选", "房源", "看看", "帮我", "推荐", "附近", "周边"]
    blockers = ["可以租吗", "详细", "离地铁", "租这套", "退租", "下架", "比价", "挂牌"]
    return any(k in text for k in keywords) and not any(k in text for k in blockers)


def pick_reference_house(message: str, state: SessionState) -> Optional[str]:
    m = re.search(r"(HF_\d+)", message)
    if m:
        return m.group(1)

    source = state.last_all_results or state.last_results
    if not source:
        return state.last_house_id

    if "最开始" in message and state.first_house_id:
        return state.first_house_id

    if "便宜" in message:
        cheapest = min(source, key=lambda x: x.get("price", 10**9))
        return cheapest.get("house_id")
    if "最贵" in message:
        expensive = max(source, key=lambda x: x.get("price", -1))
        return expensive.get("house_id")

    idx_map = {"第一套": 0, "第二套": 1, "第三套": 2, "第四套": 3, "第五套": 4}
    for token, idx in idx_map.items():
        if token in message and idx < len(source):
            return source[idx].get("house_id")

    if any(x in message for x in ["这套", "那套", "该房源", "它"]):
        if state.last_house_id:
            return state.last_house_id
        return source[0].get("house_id")

    return state.last_house_id


def extract_house_fields(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "house_id": item.get("house_id"),
        "community": item.get("community"),
        "district": item.get("district"),
        "area": item.get("area"),
        "price": item.get("price"),
        "subway_distance": item.get("subway_distance"),
        "noise_level": item.get("noise_level"),
        "tags": item.get("tags") or [],
        "status": item.get("status"),
        "elevator": item.get("elevator"),
        "bedrooms": item.get("bedrooms"),
        "rental_type": item.get("rental_type"),
    }


def local_post_filter(items: List[Dict[str, Any]], message: str) -> List[Dict[str, Any]]:
    # 保持默认顺序，只做稳定过滤
    out = items
    if "安静" in message:
        out = [x for x in out if x.get("noise_level") in ["安静", "中等", None]]
    if "不要临街" in message or "不临街" in message:
        out = [x for x in out if x.get("noise_level") not in ["临街", "吵闹"]]
    if "采光好" in message:
        out = [x for x in out if ("采光好" in (x.get("tags") or [])) or x.get("orientation") in ["朝南", "南北"]]
    return out


def format_house_query_response(message: str, house_ids: List[str]) -> str:
    payload = {"message": message, "houses": house_ids}
    return json.dumps(payload, ensure_ascii=False)


def build_detail_text(detail: Dict[str, Any]) -> str:
    d = detail.get("data", {})
    if not d:
        return "未找到该房源详情。"
    return (
        f"房源 {d.get('house_id')}：{d.get('district', '-')}{d.get('area', '-')}{d.get('community', '-')}, "
        f"{d.get('bedrooms', '-') }室{d.get('livingrooms', '-') }厅{d.get('bathrooms', '-') }卫, "
        f"{d.get('area_sqm', '-') }㎡, {d.get('decoration', '-') }, {d.get('orientation', '-') }, "
        f"{d.get('price', '-') }元/月, 地铁约{d.get('subway_distance', '-') }米, 状态:{d.get('status', '-') }。"
    )


def build_listings_text(house_id: str, listings_resp: Dict[str, Any]) -> str:
    items = ((listings_resp.get("data") or {}).get("items")) or []
    if not items:
        return f"{house_id} 暂无可用的跨平台挂牌信息。"
    parts: List[str] = []
    for it in items[:3]:
        platform = it.get("listing_platform", "-")
        status = it.get("status", "-")
        price = it.get("price", "-")
        parts.append(f"{platform}:{price}元/月({status})")
    return f"{house_id} 各平台挂牌：{'；'.join(parts)}。"


def update_state_by_items(state: SessionState, items: List[Dict[str, Any]]) -> None:
    state.last_all_results = items
    top_items = items[:5]
    state.last_results = top_items
    if top_items:
        first = top_items[0]
        state.last_house_id = first.get("house_id")
        state.last_community = first.get("community") or state.last_community
        if not state.first_house_id:
            state.first_house_id = first.get("house_id")


def build_app() -> FastAPI:
    app = FastAPI(title="rent-agent")
    sessions: Dict[str, SessionState] = {}

    @app.post("/api/v1/chat")
    def chat(req: ChatRequest) -> Dict[str, Any]:
        started = time.time()
        tool_results: List[ToolResult] = []

        if not AGENT_USER_ID:
            raise HTTPException(status_code=500, detail="缺少环境变量 AGENT_USER_ID")

        state = sessions.setdefault(req.session_id, SessionState())
        client = SimulatorClient(AGENT_USER_ID)
        message = req.message.strip()

        try:
            if not state.initialized:
                init_resp = client.init_houses()
                state.initialized = True
                tool_results.append(ToolResult("api.houses.init", True, json.dumps(init_resp, ensure_ascii=False)[:300]))
        except Exception as exc:
            tool_results.append(ToolResult("api.houses.init", False, str(exc)))

        platform = parse_platform(message)
        if platform:
            state.platform = platform

        try:
            # 租房动作
            if any(k in message for k in ["我想租", "租这套", "租它", "帮我租"]):
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定要租的房源ID（如 HF_67）或先筛选房源。"
                else:
                    p = state.platform or DEFAULT_PLATFORM
                    rent_resp = client.rent(house_id, p)
                    state.last_house_id = house_id
                    tool_results.append(ToolResult("api.houses.rent", True, json.dumps(rent_resp, ensure_ascii=False)[:300]))
                    response_text = f"已为您提交租房操作：{house_id}（平台：{p}）。"

            elif "退租" in message:
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定要退租的房源ID。"
                else:
                    p = state.platform or DEFAULT_PLATFORM
                    resp = client.terminate(house_id, p)
                    tool_results.append(ToolResult("api.houses.terminate", True, json.dumps(resp, ensure_ascii=False)[:300]))
                    response_text = f"已提交退租操作：{house_id}（平台：{p}）。"

            elif "下架" in message:
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定要下架的房源ID。"
                else:
                    p = state.platform or DEFAULT_PLATFORM
                    resp = client.offline(house_id, p)
                    tool_results.append(ToolResult("api.houses.offline", True, json.dumps(resp, ensure_ascii=False)[:300]))
                    response_text = f"已提交下架操作：{house_id}（平台：{p}）。"

            elif "可以租吗" in message:
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先告诉我房源ID，或先让我给您筛选房源。"
                else:
                    detail = client.house_detail(house_id)
                    tool_results.append(ToolResult("api.houses.detail", True, json.dumps(detail, ensure_ascii=False)[:300]))
                    d = detail.get("data", {})
                    state.last_house_id = house_id
                    if d.get("status") == "可租":
                        response_text = f"{house_id} 当前可租。"
                    else:
                        response_text = f"{house_id} 当前状态为 {d.get('status')}。"

            elif "详细" in message or "详细情况" in message or "详情" in message:
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定房源ID，或先筛选一批房源。"
                else:
                    detail = client.house_detail(house_id)
                    tool_results.append(ToolResult("api.houses.detail", True, json.dumps(detail, ensure_ascii=False)[:300]))
                    state.last_house_id = house_id
                    response_text = build_detail_text(detail)

            elif "离地铁" in message:
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定房源ID，或先筛选房源。"
                else:
                    detail = client.house_detail(house_id)
                    tool_results.append(ToolResult("api.houses.detail", True, json.dumps(detail, ensure_ascii=False)[:300]))
                    d = detail.get("data", {})
                    state.last_house_id = house_id
                    response_text = f"{house_id} 距最近地铁约 {d.get('subway_distance', '未知')} 米。"

            elif wants_listing_compare(message):
                house_id = pick_reference_house(message, state)
                if not house_id:
                    response_text = "请先指定房源ID（如 HF_67），或先筛选一批候选房源。"
                else:
                    listings = client.house_listings(house_id)
                    tool_results.append(
                        ToolResult("api.houses.listings", True, json.dumps(listings, ensure_ascii=False)[:300])
                    )
                    state.last_house_id = house_id
                    response_text = build_listings_text(house_id, listings)

            elif wants_nearby_facilities(message) is not None:
                community = parse_community_from_message(message, state)
                if not community:
                    response_text = "请先告诉我小区名，或先筛选出一套房源后再查询周边配套。"
                else:
                    lm_type = wants_nearby_facilities(message)
                    resp = client.nearby_landmarks(community, lm_type)
                    tool_results.append(
                        ToolResult("api.houses.nearby_landmarks", True, json.dumps(resp, ensure_ascii=False)[:300])
                    )
                    items = ((resp.get("data") or {}).get("items")) or []
                    if not items:
                        response_text = f"{community} 附近暂无匹配的配套地标。"
                    else:
                        names = [str(x.get("name")) for x in items[:5] if x.get("name")]
                        response_text = f"{community} 附近可参考：{'、'.join(names)}。"

            elif parse_landmark_nearby_keyword(message):
                keyword = parse_landmark_nearby_keyword(message)
                lm_resp = client.search_landmark(keyword or "")
                tool_results.append(ToolResult("api.landmarks.search", True, json.dumps(lm_resp, ensure_ascii=False)[:300]))
                lm_items = ((lm_resp.get("data") or {}).get("items")) or []
                if not lm_items:
                    response_text = format_house_query_response(f"未找到地标“{keyword}”，请换个关键词。", [])
                else:
                    landmark_id = lm_items[0].get("id")
                    nearby = client.houses_nearby_landmark(landmark_id, None, state.platform)
                    tool_results.append(
                        ToolResult("api.houses.nearby", True, json.dumps(nearby, ensure_ascii=False)[:300])
                    )
                    items = ((nearby.get("data") or {}).get("items")) or []
                    items = [extract_house_fields(x) for x in items]
                    items = local_post_filter(items, message)
                    update_state_by_items(state, items)
                    house_ids = [x["house_id"] for x in state.last_results if x.get("house_id")]
                    response_text = format_house_query_response(
                        f"为您找到{len(house_ids)}套“{keyword}附近”候选房源（最多展示5套）。", house_ids
                    )

            elif "小区" in message and any(k in message for k in ["房源", "还有", "看看", "找"]):
                community = parse_community_from_message(message, state)
                if not community:
                    response_text = format_house_query_response("请告诉我要查询的小区名。", [])
                else:
                    resp = client.list_houses_by_community(community, state.platform)
                    tool_results.append(
                        ToolResult("api.houses.by_community", True, json.dumps(resp, ensure_ascii=False)[:300])
                    )
                    items = ((resp.get("data") or {}).get("items")) or []
                    items = [extract_house_fields(x) for x in items]
                    items = local_post_filter(items, message)
                    update_state_by_items(state, items)
                    house_ids = [x["house_id"] for x in state.last_results if x.get("house_id")]
                    response_text = format_house_query_response(
                        f"为您找到{len(house_ids)}套该小区候选房源（最多展示5套）。", house_ids
                    )

            elif is_search_query(message):
                state.filters = parse_filters(message, state.filters)
                api_resp = client.list_houses(state.filters, state.platform)
                tool_results.append(ToolResult("api.houses.by_platform", True, json.dumps(api_resp, ensure_ascii=False)[:300]))

                data = api_resp.get("data", {})
                items = data.get("items") or []
                items = [extract_house_fields(x) for x in items]
                items = local_post_filter(items, message)

                # 默认按API返回顺序，只有显式排序参数时才依赖后端排序
                update_state_by_items(state, items)
                house_ids = [x["house_id"] for x in state.last_results if x.get("house_id")]

                response_text = format_house_query_response(
                    f"为您找到{len(house_ids)}套候选房源（最多展示5套）。", house_ids
                )

            else:
                if message in ["你好", "您好", "hi", "hello"]:
                    response_text = "您好，我可以帮您筛选房源、查询详情、并执行租房/退租/下架操作。"
                elif "重置" in message:
                    init_resp = client.init_houses()
                    tool_results.append(ToolResult("api.houses.init", True, json.dumps(init_resp, ensure_ascii=False)[:300]))
                    response_text = "已完成房源数据重置。"
                else:
                    response_text = "请告诉我租房条件（如：海淀两居、预算8000以内、近地铁、有电梯）。"

            status = "success"
        except Exception as exc:
            status = "error"
            response_text = f"处理失败：{exc}"
            tool_results.append(ToolResult("agent", False, str(exc)))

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
