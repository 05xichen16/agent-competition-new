#!/usr/bin/env python3
"""
智找安居·马年省心办 —— 租房 AI Agent v4
融合多Agent架构的高准确率优势 + 单Agent架构的低token消耗
"""

import json
import time
import re
import logging
import traceback
from flask import Flask, request, jsonify
import requests as http_requests

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ============================================================
# Configuration
# ============================================================
USER_ID = "h00949123"
API_BASE = "http://7.225.29.223:8080"
MODEL_PORT = 8888

# ============================================================
# Session management
# ============================================================
sessions = {}

DEFAULT_PLATFORM = "安居客"

LANDMARK_CACHE_TTL_SEC = 1800
landmark_cache = {
    "loaded_at": 0.0,
    "items": [],
    "name_to_id": {},
    "subway_area_aliases": [],
}

# ============================================================
# District normalization
# ============================================================
BASE_DISTRICT_NORM = {
    "海淀区": "海淀", "朝阳区": "朝阳", "大兴区": "大兴", "通州区": "通州",
    "昌平区": "昌平", "房山区": "房山", "西城区": "西城", "丰台区": "丰台",
    "顺义区": "顺义", "东城区": "东城",
}

BASE_AREA_KEYWORDS = [
    "望京", "西二旗", "上地", "清河", "国贸", "中关村", "回龙观",
    "天通苑", "双井", "亦庄", "通州北苑", "三里屯", "酒仙桥"
]

DISTRICT_NORM = dict(BASE_DISTRICT_NORM)
AREA_KEYWORDS = list(BASE_AREA_KEYWORDS)
DYNAMIC_TAGS = []

BASE_TAG_ALIASES = {
    "包水电": "免水电费",
    "免水电": "免水电费",
    "无中介": "无中介",
    "免中介": "无中介",
    "可短租": "可短租",
    "可月付": "可月付",
    "南北通透": "南北通透",
}

def norm_district(val):
    if not val:
        return val
    parts = [v.strip() for v in str(val).split(",")]
    return ",".join(DISTRICT_NORM.get(p, p.rstrip("区")) for p in parts)


def _extract_areas_from_text(text):
    content = str(text or "")
    found = [x for x in AREA_KEYWORDS if x in content]
    # 缓存地标中的地铁站名（如"西二旗站" -> "西二旗"）也作为商圈候选
    for alias in landmark_cache.get("subway_area_aliases", []):
        if alias and alias in content:
            found.append(alias)
    seen = set()
    return [x for x in found if not (x in seen or seen.add(x))]


def _merge_csv_values(v1, v2_list):
    base = []
    if v1:
        base = [x.strip() for x in str(v1).split(",") if x.strip()]
    seen = set()
    merged = []
    for x in base + list(v2_list):
        if x not in seen:
            seen.add(x)
            merged.append(x)
    return ",".join(merged)


def _normalize_search_args_by_user(args, user_text):
    if not isinstance(args, dict):
        return args
    areas = _extract_areas_from_text(user_text)
    if not areas:
        return args
    out = dict(args)
    out["area"] = _merge_csv_values(out.get("area"), areas)
    return out


def _extract_tag_filters_from_text(user_text):
    content = str(user_text or "")
    content_lower = content.lower()
    matched = []
    seen = set()

    for keyword, tag_val in BASE_TAG_ALIASES.items():
        if keyword in content or keyword.lower() in content_lower:
            if tag_val not in seen:
                seen.add(tag_val)
                matched.append(tag_val)

    for tag in DYNAMIC_TAGS:
        t = str(tag or "").strip()
        if not t:
            continue
        if t in content or t.lower() in content_lower:
            if t not in seen:
                seen.add(t)
                matched.append(t)

    return matched


# ============================================================
# Drop useless fields from API response to save tokens
# ============================================================
DROP_KEYS = {"longitude", "latitude", "listing_url", "coordinate_system"}

def drop_keys(obj):
    if isinstance(obj, dict):
        return {k: drop_keys(v) for k, v in obj.items() if k not in DROP_KEYS}
    if isinstance(obj, list):
        return [drop_keys(x) for x in obj]
    return obj


def _safe_json_loads(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def _extract_items_and_total(payload):
    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    if not isinstance(data, dict):
        return [], 0
    items = data.get("items") if isinstance(data.get("items"), list) else data.get("list")
    if not isinstance(items, list):
        return [], 0
    total = data.get("total")
    if not isinstance(total, int):
        total = len(items)
    return items, total


# ============================================================
# Tool definitions - 吸收对方详细的description
# ============================================================
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_houses_by_platform",
            "description": "多条件组合搜索房源。不传listing_platform默认安居客。",
            "parameters": {
                "type": "object",
                "properties": {
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
                    "district": {"type": "string", "description": "行政区简称，逗号分隔。如：海淀,朝阳"},
                    "area": {"type": "string", "description": "商圈，逗号分隔。如：西二旗,上地"},
                    "min_price": {"type": "integer"},
                    "max_price": {"type": "integer"},
                    "bedrooms": {"type": "string", "description": "卧室数，逗号分隔。1/2/3"},
                    "rental_type": {"type": "string", "description": "整租/合租"},
                    "decoration": {"type": "string", "description": "精装/简装/豪华/毛坯"},
                    "orientation": {"type": "string", "description": "朝南/南北/东西"},
                    "elevator": {"type": "string", "description": "true/false"},
                    "min_area": {"type": "integer"},
                    "max_area": {"type": "integer"},
                    "subway_line": {"type": "string", "description": "如13号线、昌平线"},
                    "max_subway_dist": {"type": "integer", "description": "距地铁最大米数。近地铁800，可达1000"},
                    "subway_station": {"type": "string"},
                    "utilities_type": {"type": "string", "description": "如民水民电"},
                    "available_from_before": {"type": "string", "description": "YYYY-MM-DD"},
                    "commute_to_xierqi_max": {"type": "integer", "description": "到西二旗通勤上限(分钟)"},
                    "sort_by": {"type": "string", "description": "price/area/subway"},
                    "sort_order": {"type": "string", "description": "asc/desc"},
                    "page": {"type": "integer"},
                    "page_size": {"type": "integer"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_house_by_id",
            "description": "按ID获取房源完整详情。",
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
            "description": "获取某房源在各平台的挂牌记录和价格。",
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
            "description": "按小区名查所有可租房源。默认安居客。",
            "parameters": {
                "type": "object",
                "properties": {
                    "community": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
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
            "name": "get_houses_nearby",
            "description": "以地标为圆心查附近房源。需先获取landmark_id。",
            "parameters": {
                "type": "object",
                "properties": {
                    "landmark_id": {"type": "string", "description": "地标ID如SS_001"},
                    "max_distance": {"type": "number", "description": "最大距离(米)，默认2000"},
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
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
            "description": "查小区周边商超/公园。",
            "parameters": {
                "type": "object",
                "properties": {
                    "community": {"type": "string"},
                    "type": {"type": "string", "description": "shopping/park"},
                    "max_distance_m": {"type": "number"},
                },
                "required": ["community"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_landmarks",
            "description": "获取地标列表，可按category和district筛选。",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "subway/company/landmark"},
                    "district": {"type": "string"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_landmark_by_name",
            "description": "按名称精确查地标，返回landmark_id。无结果时用search_landmarks。",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_landmarks",
            "description": "关键词模糊搜地标。",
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
            "name": "get_house_stats",
            "description": "房源统计数据。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rent_house",
            "description": "执行租房，将房源设为已租。用户明确确认租下时才调用。默认安居客。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
                },
                "required": ["house_id", "listing_platform"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "terminate_rental",
            "description": "执行退租，恢复为可租。默认安居客。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
                },
                "required": ["house_id", "listing_platform"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "take_offline",
            "description": "执行下架。默认安居客。",
            "parameters": {
                "type": "object",
                "properties": {
                    "house_id": {"type": "string"},
                    "listing_platform": {"type": "string", "enum": ["链家", "安居客", "58同城"]},
                },
                "required": ["house_id", "listing_platform"],
            },
        },
    },
]

# ============================================================
# System prompt
# ============================================================
SYSTEM_PROMPT = """北京租房AI助手。当前日期2026年3月。

## 规则
1. 用户只是抱怨/倾诉（"采光不好""通勤长"）无具体条件时→共情回应并引导说出条件，不搜索。有明确条件（区域/户型/预算等）→立即搜索。
2. "更好/最好/优先"等软性偏好不作为搜索参数。结果为0条时去掉非核心条件重搜。
3. district传简称（海淀/朝阳/大兴等不加"区"）。望京/西二旗/上地等商圈词传area不传district。
4. "租这套/就这套了/帮我租"→调rent_house。"可以租吗/能租吗"→只查状态不租。未指定平台默认安居客。
5. 任何涉及房源的回复必须先调用工具获取数据，严禁凭记忆或编造回复。tags可引用。
6. 找地标附近房源：先search_landmarks获取landmark_id→再get_houses_nearby。
7. 用户说"这套/那套"时根据对话上下文判断指哪套，无法确定则询问。
8. 日期默认2026年。用户说"3月10日"→available_from_before传"2026-03-10"，不要用其他年份。
9. 用户没有明确说"整租"或"合租"时，不要传rental_type参数。
10. "安静""包水电""免中介"等描述不是搜索参数，不要传入utilities_type或其他参数。这些在搜索结果的tags/hidden_noise_level中体现，由系统自动过滤。

## 输出格式
闲聊→自然语言（简短回复）。房源相关→纯JSON：
{"message":"简要说明","houses":["HF_13","HF_14"]}
houses只放纯ID，最多5个。message简明扼要，每套房一句话概括核心信息即可。不要排序除非用户要求。"""

# ============================================================
# API helpers
# ============================================================
http_session = http_requests.Session()

def _headers(need_user_id=True):
    return {"X-User-ID": USER_ID} if need_user_id else {}

def _strip_none(d):
    return {k: v for k, v in d.items() if v is not None and str(v).strip()}

def _safe_get(url, params=None, headers=None, timeout=15):
    try:
        resp = http_session.get(url, params=params, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)

def _safe_post(url, params=None, headers=None, timeout=15):
    try:
        resp = http_session.post(url, params=params, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


def refresh_search_vocab_once(max_pages=30, page_size=200):
    """服务启动时调用一次：从房源数据动态构建 area 词表和 district 规范化映射。"""
    area_keywords = list(BASE_AREA_KEYWORDS)
    area_seen = set(area_keywords)
    district_norm = dict(BASE_DISTRICT_NORM)
    district_seen = {str(v).strip() for v in district_norm.values() if str(v).strip()}
    tag_seen = set()

    page = 1
    total_pages = 1
    loaded_any = False

    while page <= total_pages and page <= max_pages:
        params = {"page": page, "page_size": page_size}
        text = _safe_get(f"{API_BASE}/api/houses/by_platform", params=params, headers=_headers())
        data = _safe_json_loads(text)
        if not isinstance(data, dict) or data.get("code") not in (None, 0):
            break

        items, total = _extract_items_and_total(data)
        if page == 1:
            total_pages = max(1, (int(total) + page_size - 1) // page_size) if total else 1
        if not items:
            break

        loaded_any = True
        for it in items:
            if not isinstance(it, dict):
                continue

            area = str(it.get("area") or "").strip()
            if area and len(area) >= 2 and area not in area_seen:
                area_seen.add(area)
                area_keywords.append(area)

            district = str(it.get("district") or "").strip()
            if district:
                norm = district.rstrip("区").strip()
                if norm:
                    district_seen.add(norm)

            tags = it.get("tags") or []
            if isinstance(tags, list):
                for t in tags:
                    tag = str(t or "").strip()
                    if tag:
                        tag_seen.add(tag)

        page += 1

    if not loaded_any:
        logger.warning("Search vocab init skipped: failed to load houses from /api/houses/by_platform")
        return False

    for norm in district_seen:
        district_norm[norm] = norm
        district_norm[f"{norm}区"] = norm

    AREA_KEYWORDS[:] = area_keywords
    DISTRICT_NORM.clear()
    DISTRICT_NORM.update(district_norm)
    DYNAMIC_TAGS[:] = sorted(tag_seen, key=len, reverse=True)

    logger.info(
        "Search vocab initialized once: areas=%s districts=%s tags=%s",
        len(AREA_KEYWORDS), len(district_seen), len(DYNAMIC_TAGS)
    )
    return True


def _build_landmark_cache(items):
    name_to_id = {}
    subway_aliases = []
    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("name") or "").strip()
        if not name:
            continue
        lid = str(it.get("id") or "").strip()
        if lid:
            name_to_id[name] = lid
        # 仅用地铁站名提取商圈候选，避免公司名污染area
        if str(it.get("category") or "") == "subway":
            alias = name.replace("地铁站", "").replace("站", "").strip()
            if 2 <= len(alias) <= 8:
                subway_aliases.append(alias)

    seen = set()
    subway_aliases = [x for x in subway_aliases if not (x in seen or seen.add(x))]
    landmark_cache["items"] = items
    landmark_cache["name_to_id"] = name_to_id
    landmark_cache["subway_area_aliases"] = subway_aliases
    landmark_cache["loaded_at"] = time.time()


def refresh_landmark_cache(force=False):
    now = time.time()
    loaded_at = float(landmark_cache.get("loaded_at") or 0)
    if not force and loaded_at and (now - loaded_at) < LANDMARK_CACHE_TTL_SEC:
        return True

    text = _safe_get(f"{API_BASE}/api/landmarks")
    data = _safe_json_loads(text)
    if not isinstance(data, dict):
        return False
    if data.get("code") not in (None, 0):
        return False
    items, _ = _extract_items_and_total(data)
    if not items and isinstance((data.get("data") or {}).get("items"), list):
        items = (data.get("data") or {}).get("items")
    if not isinstance(items, list):
        return False
    _build_landmark_cache(items)
    logger.info("Landmark cache refreshed: %s items", len(items))
    return True


def resolve_landmark_id(value):
    if not value:
        return value
    text = str(value).strip()
    if re.match(r"^[A-Z]+_\d+$", text):
        return text
    lid = landmark_cache.get("name_to_id", {}).get(text)
    return lid or text


# ============================================================
# Tool execution
# ============================================================
def execute_tool(name, args, user_text=None):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except:
            args = {}

    if name == "search_houses_by_platform":
        args = _normalize_search_args_by_user(args, user_text)

        # utilities_type只支持"民水民电/商水商电"，其他值（如"包水电"）清除
        ut = args.get("utilities_type")
        if ut and ut not in ("民水民电", "商水商电"):
            args.pop("utilities_type", None)

        params = _strip_none({
            "listing_platform": args.get("listing_platform"),
            "district": norm_district(args.get("district")) if args.get("district") else None,
            "area": args.get("area"),
            "min_price": args.get("min_price"),
            "max_price": args.get("max_price"),
            "bedrooms": args.get("bedrooms"),
            "rental_type": args.get("rental_type"),
            "decoration": args.get("decoration"),
            "orientation": args.get("orientation"),
            "elevator": args.get("elevator"),
            "min_area": args.get("min_area"),
            "max_area": args.get("max_area"),
            "property_type": args.get("property_type"),
            "subway_line": args.get("subway_line"),
            "max_subway_dist": args.get("max_subway_dist"),
            "subway_station": args.get("subway_station"),
            "utilities_type": args.get("utilities_type"),
            "available_from_before": args.get("available_from_before"),
            "commute_to_xierqi_max": args.get("commute_to_xierqi_max"),
            "sort_by": args.get("sort_by"),
            "sort_order": args.get("sort_order"),
            "page": args.get("page"),
            "page_size": args.get("page_size"),
        })
        # 强制page_size
        if "page_size" not in params or int(params.get("page_size", 0)) < 200:
            params["page_size"] = 200
        text = _safe_get(f"{API_BASE}/api/houses/by_platform", params=params, headers=_headers())
        data = _safe_json_loads(text)

        # 0结果自动放宽非核心条件重查（提升命中率）
        if isinstance(data, dict):
            items, total = _extract_items_and_total(data)
            if total == 0 and len(items) == 0:
                retry_params = dict(params)
                for k in ["elevator", "decoration", "orientation", "property_type", "utilities_type", "rental_type"]:
                    retry_params.pop(k, None)
                # 仅当确实放宽了条件才重试
                if retry_params != params:
                    retry_text = _safe_get(
                        f"{API_BASE}/api/houses/by_platform",
                        params=retry_params,
                        headers=_headers()
                    )
                    retry_data = _safe_json_loads(retry_text)
                    if isinstance(retry_data, dict):
                        retry_data = drop_keys(retry_data)
                        meta = retry_data.setdefault("meta", {})
                        if isinstance(meta, dict):
                            meta["fallback_relaxed"] = True
                            meta["dropped_filters"] = [
                                x for x in ["elevator", "decoration", "orientation", "property_type", "utilities_type", "rental_type"]
                                if x in params
                            ]
                        return json.dumps(retry_data, ensure_ascii=False)
                    return retry_text

        # 过滤无用字段
        if isinstance(data, dict):
            return json.dumps(drop_keys(data), ensure_ascii=False)
        return text

    elif name == "get_house_by_id":
        text = _safe_get(f"{API_BASE}/api/houses/{args['house_id']}", headers=_headers())
        try:
            return json.dumps(drop_keys(json.loads(text)), ensure_ascii=False)
        except:
            return text

    elif name == "get_house_listings":
        text = _safe_get(f"{API_BASE}/api/houses/listings/{args['house_id']}", headers=_headers())
        try:
            return json.dumps(drop_keys(json.loads(text)), ensure_ascii=False)
        except:
            return text

    elif name == "get_houses_by_community":
        params = _strip_none({
            "community": args.get("community"),
            "listing_platform": args.get("listing_platform"),
            "page": args.get("page"),
            "page_size": args.get("page_size", 200),
        })
        text = _safe_get(f"{API_BASE}/api/houses/by_community", params=params, headers=_headers())
        try:
            return json.dumps(drop_keys(json.loads(text)), ensure_ascii=False)
        except:
            return text

    elif name == "get_houses_nearby":
        landmark_id = resolve_landmark_id(args.get("landmark_id"))
        params = _strip_none({
            "landmark_id": landmark_id,
            "max_distance": args.get("max_distance"),
            "listing_platform": args.get("listing_platform"),
            "page": args.get("page"),
            "page_size": args.get("page_size", 200),
        })
        text = _safe_get(f"{API_BASE}/api/houses/nearby", params=params, headers=_headers())
        try:
            return json.dumps(drop_keys(json.loads(text)), ensure_ascii=False)
        except:
            return text

    elif name == "get_nearby_landmarks":
        params = _strip_none({
            "community": args.get("community"),
            "type": args.get("type"),
            "max_distance_m": args.get("max_distance_m"),
        })
        return _safe_get(f"{API_BASE}/api/houses/nearby_landmarks", params=params, headers=_headers())

    elif name == "get_landmarks":
        params = _strip_none({
            "category": args.get("category"),
            "district": norm_district(args.get("district")) if args.get("district") else None,
        })
        return _safe_get(f"{API_BASE}/api/landmarks", params=params)

    elif name == "get_landmark_by_name":
        return _safe_get(f"{API_BASE}/api/landmarks/name/{args['name']}")

    elif name == "search_landmarks":
        params = _strip_none({
            "q": args.get("q"),
            "category": args.get("category"),
            "district": norm_district(args.get("district")) if args.get("district") else None,
        })
        return _safe_get(f"{API_BASE}/api/landmarks/search", params=params)

    elif name == "get_house_stats":
        return _safe_get(f"{API_BASE}/api/houses/stats", headers=_headers())

    elif name == "rent_house":
        return _safe_post(
            f"{API_BASE}/api/houses/{args['house_id']}/rent",
            params={"listing_platform": args.get("listing_platform", DEFAULT_PLATFORM)},
            headers=_headers())

    elif name == "terminate_rental":
        return _safe_post(
            f"{API_BASE}/api/houses/{args['house_id']}/terminate",
            params={"listing_platform": args.get("listing_platform", DEFAULT_PLATFORM)},
            headers=_headers())

    elif name == "take_offline":
        return _safe_post(
            f"{API_BASE}/api/houses/{args['house_id']}/offline",
            params={"listing_platform": args.get("listing_platform", DEFAULT_PLATFORM)},
            headers=_headers())

    else:
        return json.dumps({"error": f"Unknown tool: {name}"}, ensure_ascii=False)


def _tool_success(output_text):
    parsed = _safe_json_loads(output_text)
    if isinstance(parsed, dict):
        if "error" in parsed:
            return False
        if parsed.get("code") not in (None, 0):
            return False
    return True


def _extract_house_ids_from_tool_output(output_text):
    parsed = _safe_json_loads(output_text)
    if not isinstance(parsed, dict):
        return []
    items, _ = _extract_items_and_total(parsed)
    ids = []
    for it in items:
        if isinstance(it, dict) and it.get("house_id"):
            ids.append(str(it["house_id"]))
    if not ids:
        data = parsed.get("data", {})
        if isinstance(data, dict) and data.get("house_id"):
            ids.append(str(data["house_id"]))
    seen = set()
    return [x for x in ids if not (x in seen or seen.add(x))]


# ★ 修改: 只在用户消息中有显式HF_xxx时返回ID，否则返回None交给模型判断
def _resolve_house_id(user_message, state):
    """只识别显式HF_xxx，不再猜测指代。"""
    m = re.search(r"\bHF_\d+\b", user_message or "")
    if m:
        return m.group(0)
    return None


def _try_fast_action(user_message, state):
    text = user_message or ""
    house_id = _resolve_house_id(text, state)
    platform = state.get("last_platform") or DEFAULT_PLATFORM

    check_rentable_signals = ["可以租吗", "能租吗", "可租吗", "还能租吗", "还在吗"]
    if any(k in text for k in check_rentable_signals):
        if not house_id:
            return None
        output = execute_tool("get_house_by_id", {"house_id": house_id})
        parsed = _safe_json_loads(output) or {}
        data = parsed.get("data", parsed) if isinstance(parsed, dict) else {}
        status = str(data.get("status", "")).strip()
        if status in {"可租", "available", "AVAILABLE"}:
            msg = f"{house_id} 当前可租。"
        elif status:
            msg = f"{house_id} 当前状态为{status}。"
        else:
            msg = f"已查询{house_id}状态，但未返回明确可租状态。"
        return json.dumps({"message": msg, "houses": [house_id]}, ensure_ascii=False), [
            {"name": "get_house_by_id", "success": _tool_success(output), "output": output[:500]}
        ]

    if any(k in text for k in ["退租", "不租了"]):
        if not house_id:
            return None
        output = execute_tool("terminate_rental", {"house_id": house_id, "listing_platform": platform})
        return json.dumps({"message": f"已提交退租操作：{house_id}", "houses": [house_id]}, ensure_ascii=False), [
            {"name": "terminate_rental", "success": _tool_success(output), "output": output[:500]}
        ]

    if "下架" in text:
        if not house_id:
            return None
        output = execute_tool("take_offline", {"house_id": house_id, "listing_platform": platform})
        return json.dumps({"message": f"已提交下架操作：{house_id}", "houses": [house_id]}, ensure_ascii=False), [
            {"name": "take_offline", "success": _tool_success(output), "output": output[:500]}
        ]

    rent_signals = ["租这套", "就这套", "帮我租", "我要这个", "我想租", "定这套"]
    if any(k in text for k in rent_signals):
        if not house_id:
            return None
        output = execute_tool("rent_house", {"house_id": house_id, "listing_platform": platform})
        state["last_house_id"] = house_id
        return json.dumps({"message": f"已提交租房操作：{house_id}", "houses": [house_id]}, ensure_ascii=False), [
            {"name": "rent_house", "success": _tool_success(output), "output": output[:500]}
        ]

    return None


def _has_explicit_sort_requirement(text):
    if not text:
        return False
    keywords = [
        "按价格", "价格从低到高", "价格从高到低", "最便宜", "最贵",
        "按面积", "面积从大到小", "面积从小到大",
        "离地铁最近", "地铁距离最近", "排序", "sort"
    ]
    return any(k in text for k in keywords)


def _default_sort_houses(houses):
    """按HF_后面的数字升序排列"""
    if not isinstance(houses, list) or not houses:
        return []
    def _sort_key(hid):
        m = re.search(r'HF_(\d+)', str(hid))
        return int(m.group(1)) if m else float('inf')
    seen = set()
    unique = [x for x in houses if x and not (x in seen or seen.add(x))]
    return sorted(unique, key=_sort_key)


# ============================================================
# Smart truncation for large search results
# ============================================================
def truncate_result(text, max_items=None, max_chars=10000):
    """智能截断：先按条数截断 → 精简字段 → 减少条数，保证JSON完整。"""
    try:
        data = json.loads(text)
    except:
        return text[:max_chars] if len(text) > max_chars else text

    if not isinstance(data, dict):
        return text

    inner = data.get("data", data)
    if not isinstance(inner, dict):
        return text

    items_key = "items" if "items" in inner else ("list" if "list" in inner else None)
    if not items_key or not isinstance(inner.get(items_key), list):
        return text if len(text) <= max_chars else text[:max_chars]

    items = inner[items_key]
    total = inner.get("total", len(items))

    if len(items) == 0:
        return text

    # 按条数截断（无排序需求时只保留前N条给模型）
    if max_items and len(items) > max_items:
        items = items[:max_items]

    # 精简每条记录的字段
    KEEP = {"house_id", "community", "district", "area", "price",
            "bedrooms", "area_sqm", "decoration", "orientation", "elevator",
            "rental_type", "subway_station", "subway_distance",
            "commute_to_xierqi", "tags", "status", "available_from"}

    compact = []
    for item in items:
        if isinstance(item, dict):
            compact.append({k: v for k, v in item.items() if k in KEEP})
        else:
            compact.append(item)

    # 逐步减少直到在限制内
    while len(compact) > 3:
        inner[items_key] = compact
        inner["_note"] = f"showing {len(compact)} of {total}"
        test = json.dumps(data, ensure_ascii=False)
        if len(test) <= max_chars:
            return test
        compact = compact[:max(3, len(compact) * 3 // 4)]

    inner[items_key] = compact
    inner["_note"] = f"showing {len(compact)} of {total}"
    return json.dumps(data, ensure_ascii=False)


# ============================================================
# History compression
# ============================================================
def compress_history(history):
    """压缩旧的tool result以减少token。"""
    if len(history) <= 6:
        return list(history)

    compressed = []
    for i, msg in enumerate(history):
        if msg["role"] == "tool" and i < len(history) - 4:
            content = msg.get("content", "")
            try:
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    inner = parsed.get("data", parsed)
                    if isinstance(inner, dict) and ("items" in inner or "list" in inner):
                        items_key = "items" if "items" in inner else "list"
                        total = inner.get("total", len(inner[items_key]))
                        ids = [it.get("house_id", "?") for it in inner[items_key][:20]
                               if isinstance(it, dict) and "house_id" in it]
                        summary = json.dumps({
                            "summary": f"found {total} houses",
                            "house_ids": ids
                        }, ensure_ascii=False)
                        compressed.append({
                            "role": "tool",
                            "tool_call_id": msg.get("tool_call_id", ""),
                            "content": summary
                        })
                        continue
            except:
                pass
            # 非搜索结果但太长的tool result
            if len(content) > 800:
                compressed.append({
                    "role": "tool",
                    "tool_call_id": msg.get("tool_call_id", ""),
                    "content": content[:800]
                })
            else:
                compressed.append(msg)
        elif msg["role"] == "assistant" and i < len(history) - 4:
            content = msg.get("content", "")
            if isinstance(content, str) and len(content) > 500:
                compressed.append({
                    "role": "assistant",
                    "content": content[:500]
                })
            else:
                compressed.append(msg)
        else:
            compressed.append(msg)

    return compressed


# ============================================================
# Model calling
# ============================================================
def call_model(model_ip, session_id, messages):
    url = f"http://{model_ip}:{MODEL_PORT}/v1/chat/completions"
    payload = {
        "model": "qwen3-32b",
        "messages": messages,
        "tools": TOOLS,
        "stream": False,
    }
    headers = {"Content-Type": "application/json", "Session-ID": session_id}

    last = messages[-1] if messages else {}
    logger.info(f"[Model] msgs={len(messages)} last_role={last.get('role','?')} "
                f"preview={str(last.get('content',''))[:150]}")

    resp = http_session.post(url, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()
    return resp.json()


# ============================================================
# Agent loop
# ============================================================
def run_agent(model_ip, session_id, user_message):
    logger.info(f"[{session_id}] >>> {user_message}")
    raw_user_message = user_message

    if session_id not in sessions:
        sessions[session_id] = {
            "history": [{"role": "system", "content": SYSTEM_PROMPT}],
            "initialized": False,
            "state": {
                "last_house_ids": [],
                "last_house_id": None,
                "last_platform": DEFAULT_PLATFORM,
                "explicit_sort_requested": False,
            }
        }
        logger.info(f"[{session_id}] New session")

    session = sessions[session_id]
    state = session["state"]
    state["explicit_sort_requested"] = _has_explicit_sort_requirement(user_message)

    # 地标缓存按TTL刷新，供商圈纠偏与地标ID解析使用
    refresh_landmark_cache(force=False)

    if not session["initialized"]:
        try:
            _safe_post(f"{API_BASE}/api/houses/init", headers=_headers())
            session["initialized"] = True
            logger.info(f"[{session_id}] Houses initialized")
        except Exception as e:
            logger.warning(f"[{session_id}] Init failed: {e}")

    # 明确平台意图时记忆下来，后续租/退/下架直接使用
    if "链家" in user_message:
        state["last_platform"] = "链家"
    elif "58同城" in user_message:
        state["last_platform"] = "58同城"
    elif "安居客" in user_message:
        state["last_platform"] = "安居客"

    # 显式动作快路径：仅在用户消息中有明确HF_xxx时才走快路径
    fast = _try_fast_action(user_message, state)
    if fast is not None:
        return fast

    # ★ 修改: 提供历史房源列表供模型自行判断指代，不强制指定某个ID
    history_ids = state.get("last_house_ids", [])
    last_id = state.get("last_house_id")
    if history_ids or last_id:
        hint_parts = []
        if last_id:
            hint_parts.append(f"最近讨论的房源：{last_id}")
        if history_ids and len(history_ids) > 1:
            hint_parts.append(f"本轮对话涉及过的房源：{','.join(history_ids[:10])}")
        user_message = f"{user_message}\n（参考信息：{'；'.join(hint_parts)}。请根据对话上下文判断用户实际指的是哪套。）"

    session["history"].append({"role": "user", "content": user_message})

    tool_results = []
    message = None

    for iteration in range(8):
        logger.info(f"[{session_id}] Iter {iteration+1}, history={len(session['history'])}")

        msgs = compress_history(session["history"])

        try:
            result = call_model(model_ip, session_id, msgs)
        except Exception as e:
            logger.error(f"[{session_id}] Model FAILED: {e}")
            return f"模型调用失败: {e}", []

        usage = result.get("usage", {})
        logger.info(f"[{session_id}] Tokens: p={usage.get('prompt_tokens','?')} "
                     f"c={usage.get('completion_tokens','?')} t={usage.get('total_tokens','?')}")

        choice = result["choices"][0]
        message = choice["message"]

        raw = message.get("content", None)
        if raw:
            logger.info(f"[{session_id}] Content:\n{raw[:1500]}")

        session["history"].append(message)

        tool_calls = message.get("tool_calls")
        if tool_calls:
            logger.info(f"[{session_id}] {len(tool_calls)} tool call(s)")

            # 搜索类工具集合——这些工具的结果可以直接拦截返回
            SEARCH_TOOLS = {"search_houses_by_platform", "get_houses_by_community", "get_houses_nearby"}

            for idx, tc in enumerate(tool_calls):
                fn = tc["function"]["name"]
                try:
                    fa = json.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"]
                except:
                    fa = {}

                logger.info(f"[{session_id}] Tool[{idx+1}] {fn}({json.dumps(fa, ensure_ascii=False)[:300]})")

                output = execute_tool(fn, fa, user_text=raw_user_message)

                ok = _tool_success(output)

                # ★ 搜索类工具：直接拦截，提取ID列表拼好response返回，省掉第二次模型调用
                if fn in SEARCH_TOOLS and ok:
                    parsed = _safe_json_loads(output)
                    items, total = _extract_items_and_total(parsed) if isinstance(parsed, dict) else ([], 0)

                    # 基于用户原文中的软条件做二次过滤（API不支持这些作为搜索参数）
                    user_lower = (raw_user_message or "").lower()
                    filtered_items = items
                    if "安静" in user_lower:
                        filtered_items = [it for it in filtered_items
                                          if isinstance(it, dict) and
                                          str(it.get("hidden_noise_level", "")).strip() == "安静"]
                    matched_tags = _extract_tag_filters_from_text(raw_user_message)
                    for tag_val in matched_tags:
                        filtered_items = [it for it in filtered_items
                                          if isinstance(it, dict) and
                                          tag_val in (it.get("tags") or [])]

                    ids = [str(it["house_id"]) for it in filtered_items
                           if isinstance(it, dict) and it.get("house_id")]
                    # 去重
                    seen_ids = set()
                    ids = [x for x in ids if not (x in seen_ids or seen_ids.add(x))]

                    if ids:
                        state["last_house_ids"] = ids[:20]
                        state["last_house_id"] = ids[0]
                    lp = fa.get("listing_platform")
                    if lp in {"链家", "安居客", "58同城"}:
                        state["last_platform"] = lp

                    houses = ids[:5]
                    if not state.get("explicit_sort_requested"):
                        houses = _default_sort_houses(houses)
                    filtered_total = len(ids)
                    msg = f"找到{filtered_total}套房源" if filtered_total else "未找到符合条件的房源"
                    content = json.dumps({"message": msg, "houses": houses}, ensure_ascii=False)

                    # 把简要结果记入history供后续多轮使用
                    session["history"].append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps({"summary": msg, "house_ids": ids[:20]}, ensure_ascii=False),
                    })

                    tool_results.append({"name": fn, "success": True, "output": output[:500]})
                    logger.info(f"[{session_id}] Search intercepted: {houses}")
                    return content, tool_results

                # ★ 操作类工具：直接拦截，拼固定回复返回，省掉第二次模型调用
                ACTION_TOOLS = {"rent_house", "terminate_rental", "take_offline"}
                if fn in ACTION_TOOLS:
                    house_id = fa.get("house_id", "")
                    if ok:
                        ACTION_MSG = {
                            "rent_house": f"已成功租下{house_id}",
                            "terminate_rental": f"已成功退租{house_id}",
                            "take_offline": f"已成功下架{house_id}",
                        }
                        msg = ACTION_MSG.get(fn, f"操作完成：{house_id}")
                    else:
                        msg = f"操作失败：{house_id}"
                    content = json.dumps({"message": msg, "houses": [house_id] if house_id else []}, ensure_ascii=False)
                    if house_id:
                        state["last_house_id"] = house_id

                    session["history"].append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps({"result": msg}, ensure_ascii=False),
                    })

                    tool_results.append({"name": fn, "success": ok, "output": output[:500]})
                    logger.info(f"[{session_id}] Action intercepted: {fn} {house_id} ok={ok}")
                    return content, tool_results

                # 非搜索类工具：正常截断后喂回模型
                output = truncate_result(output)

                logger.info(f"[{session_id}] Tool[{idx+1}] result len={len(output)} preview={output[:300]}")

                tool_results.append({"name": fn, "success": ok, "output": output[:500]})

                ids = _extract_house_ids_from_tool_output(output)
                if ids:
                    state["last_house_ids"] = ids[:20]
                    state["last_house_id"] = ids[0]
                if fn in SEARCH_TOOLS:
                    lp = fa.get("listing_platform")
                    if lp in {"链家", "安居客", "58同城"}:
                        state["last_platform"] = lp

                session["history"].append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": output,
                })
            continue

        # Done
        content = message.get("content", "")
        if content:
            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()

        # ★ 修改: 从最终回复中提取house_ids更新指代状态
        reply_ids = extract_house_ids(content)
        if reply_ids:
            state["last_house_id"] = reply_ids[0]
            state["last_house_ids"] = reply_ids[:20]

        logger.info(f"[{session_id}] Final ({len(content)}): {content[:500]}")
        return content, tool_results

    content = message.get("content", "") if message else "抱歉，处理超时"
    content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()

    # ★ 修改: 兜底return前也更新
    reply_ids = extract_house_ids(content)
    if reply_ids:
        state["last_house_id"] = reply_ids[0]
        state["last_house_ids"] = reply_ids[:20]

    return content, tool_results


# ============================================================
# Response formatting - 多级兜底JSON提取（吸收对方逻辑）
# ============================================================

# ★ 新增: 从可能带描述的字符串中提取纯HF_xxx编号
def _clean_house_id(raw):
    """从可能带描述的字符串中提取纯HF_xxx编号"""
    if not raw:
        return None
    m = re.search(r'\bHF_\d+\b', str(raw))
    return m.group(0) if m else None


def extract_house_ids(text):
    """从文本中提取所有HF_xxx格式的ID"""
    ids = re.findall(r"\bHF_\d+\b", text or "")
    seen = set()
    return [x for x in ids if not (x in seen or seen.add(x))]


def format_response(session_id, content, tool_results, duration_ms):
    content = (content or "").strip()
    response_text = content
    state = sessions.get(session_id, {}).get("state", {})
    explicit_sort = bool(state.get("explicit_sort_requested"))


    # (1) 直接解析为JSON
    try:
        data = json.loads(content)
        if isinstance(data, dict) and isinstance(data.get("houses"), list):
            msg = str(data.get("message", "")).strip() or "为您找到以下房源："
            # ★ 修改: 清洗houses，只保留纯HF_xxx
            houses = [h for h in (_clean_house_id(x) for x in data["houses"]) if h]
            if not explicit_sort:
                houses = _default_sort_houses(houses)
            houses = houses[:5]
            response_text = json.dumps({"message": msg, "houses": houses}, ensure_ascii=False)
            logger.info(f"[{session_id}] JSON(direct): houses={houses}")
            return _build_resp(session_id, response_text, tool_results, duration_ms)
    except:
        pass

    # (2) 去掉 ```json ``` 包裹
    cleaned = re.sub(r'^```(?:json)?\s*', '', content)
    cleaned = re.sub(r'\s*```\s*$', '', cleaned)
    try:
        data = json.loads(cleaned.strip())
        if isinstance(data, dict) and isinstance(data.get("houses"), list):
            msg = str(data.get("message", "")).strip() or "为您找到以下房源："
            houses = [h for h in (_clean_house_id(x) for x in data["houses"]) if h]
            if not explicit_sort:
                houses = _default_sort_houses(houses)
            houses = houses[:5]
            response_text = json.dumps({"message": msg, "houses": houses}, ensure_ascii=False)
            logger.info(f"[{session_id}] JSON(fenced): houses={houses}")
            return _build_resp(session_id, response_text, tool_results, duration_ms)
    except:
        pass

    # (3) 在全文中找所有可能的JSON对象
    for m in re.finditer(r'\{', content):
        start = m.start()
        depth = 0
        for i in range(start, len(content)):
            if content[i] == '{': depth += 1
            elif content[i] == '}':
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(content[start:i+1])
                        if isinstance(data, dict) and isinstance(data.get("houses"), list):
                            msg = str(data.get("message", "")).strip() or "为您找到以下房源："
                            houses = [h for h in (_clean_house_id(x) for x in data["houses"]) if h]
                            if not explicit_sort:
                                houses = _default_sort_houses(houses)
                            houses = houses[:5]
                            response_text = json.dumps({"message": msg, "houses": houses}, ensure_ascii=False)
                            logger.info(f"[{session_id}] JSON(bracket): houses={houses}")
                            return _build_resp(session_id, response_text, tool_results, duration_ms)
                    except:
                        pass
                    break

    # (4) 兜底：从回答和工具输出中提取HF_xxx
    houses = extract_house_ids(content)
    if not houses and tool_results:
        for tr in tool_results:
            houses.extend(extract_house_ids(tr.get("output", "") if isinstance(tr, dict) else ""))
        seen = set()
        houses = [x for x in houses if not (x in seen or seen.add(x))]

    if houses:
        if not explicit_sort:
            houses = _default_sort_houses(houses)
        houses = houses[:5]
        response_text = json.dumps({"message": content or "为您找到以下房源：", "houses": houses}, ensure_ascii=False)
        logger.info(f"[{session_id}] JSON(fallback): houses={houses}")

    return _build_resp(session_id, response_text, tool_results, duration_ms)


def _build_resp(session_id, response_text, tool_results, duration_ms):
    return {
        "session_id": session_id,
        "response": response_text,
        "status": "success",
        "tool_results": tool_results,
        "timestamp": int(time.time()),
        "duration_ms": duration_ms,
    }


# ============================================================
# Flask routes
# ============================================================
@app.route("/api/v1/chat", methods=["POST"])
def chat():
    start_time = time.time()
    try:
        data = request.get_json()
        model_ip = data.get("model_ip", "")
        session_id = data.get("session_id", "")
        message = data.get("message", "")

        if not session_id or not message:
            return jsonify(_build_resp(session_id, "缺少参数", [], 0)), 400

        logger.info(f"=== REQ session={session_id} existing={session_id in sessions} msg={message} ===")

        content, tool_results = run_agent(model_ip, session_id, message)
        duration_ms = int((time.time() - start_time) * 1000)
        response = format_response(session_id, content, tool_results, duration_ms)

        logger.info(f"=== RESP session={session_id} {duration_ms}ms resp={response['response'][:500]} ===")
        return jsonify(response)

    except Exception as e:
        logger.error(f"Error: {traceback.format_exc()}")
        duration_ms = int((time.time() - start_time) * 1000)
        return jsonify(_build_resp(
            data.get("session_id", "") if 'data' in dir() else "",
            f"处理出错: {e}", [], duration_ms)), 500


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        USER_ID = sys.argv[1]
    if len(sys.argv) > 2:
        API_BASE = sys.argv[2]
    refresh_search_vocab_once()
    refresh_landmark_cache(force=True)
    logger.info(f"Agent v4 starting on :8191 | user={USER_ID} | api={API_BASE}")
    app.run(host="0.0.0.0", port=8191, debug=False)
