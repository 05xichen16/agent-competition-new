http://7.225.29.223:8080/api/landmarks
{
    "code": 0,
    "message": "success",
    "data": {
        "total": 105,
        "items": [
            {
                "id": "F500_027",
                "name": "中信集团",
                "category": "company",
                "district": "朝阳",
                "longitude": 116.4612,
                "latitude": 39.9512,
                "details": {
                    "address": "北京市朝阳区新源南路6号",
                    "category": "company",
                    "company_id": "F500_027",
                    "district": "朝阳",
                    "industry": "综合",
                    "latitude": 39.9512,
                    "longitude": 116.4612,
                    "name": "中信集团",
                    "name_en": "CITIC Group",
                    "nearby_subway": "亮马桥站",
                    "rank_2024": 71,
                    "short_name": "中信"
                }
            },
            {
                "id": "SS_001",
                "name": "西二旗站",
                "category": "subway",
                "district": "海淀",
                "longitude": 116.3289,
                "latitude": 40.0567,
                "details": {
                    "category": "subway",
                    "district": "海淀",
                    "latitude": 40.0567,
                    "lines": [
                        "13号线",
                        "昌平线"
                    ],
                    "longitude": 116.3289,
                    "name": "西二旗站",
                    "station_id": "SS_001",
                    "type": "transfer"
                }
            },
            {
                "id": "SS_007",
                "name": "百子湾站",
                "category": "subway",
                "district": "朝阳",
                "longitude": 116.5017,
                "latitude": 39.8917,
                "details": {
                    "category": "subway",
                    "district": "朝阳",
                    "latitude": 39.8917,
                    "lines": [
                        "7号线"
                    ],
                    "longitude": 116.5017,
                    "name": "百子湾站",
                    "station_id": "SS_007",
                    "type": "normal"
                }
            },
            {
                "id": "SS_024",
                "name": "团结湖站",
                "category": "subway",
                "district": "朝阳",
                "longitude": 116.4567,
                "latitude": 39.9328,
                "details": {
                    "category": "subway",
                    "district": "朝阳",
                    "latitude": 39.9328,
                    "lines": [
                        "3号线",
                        "10号线"
                    ],
                    "longitude": 116.4567,
                    "name": "团结湖站",
                    "station_id": "SS_024",
                    "type": "transfer"
                }
            },
            {
                "id": "SS_035",
                "name": "北京南站",
                "category": "subway",
                "district": "丰台",
                "longitude": 116.3812,
                "latitude": 39.8712,
                "details": {
                    "category": "subway",
                    "district": "丰台",
                    "latitude": 39.8712,
                    "lines": [
                        "4号线大兴线",
                        "14号线"
                    ],
                    "longitude": 116.3812,
                    "name": "北京南站",
                    "station_id": "SS_035",
                    "type": "transfer"
                }
            },
            {
                "id": "SS_037",
                "name": "三元桥站",
                "category": "subway",
                "district": "朝阳",
                "longitude": 116.4612,
                "latitude": 39.9612,
                "details": {
                    "category": "subway",
                    "district": "朝阳",
                    "latitude": 39.9612,
                    "lines": [
                        "10号线",
                        "机场线"
                    ],
                    "longitude": 116.4612,
                    "name": "三元桥站",
                    "station_id": "SS_037",
                    "type": "transfer"
                }
            },
            ...
        ]
    }
}


/api/landmarks/search?q=朝阳
{
    "code": 0,
    "message": "success",
    "data": {
        "total": 3,
        "items": [
            {
                "id": "LM_005",
                "name": "朝阳大悦城",
                "category": "landmark",
                "district": "朝阳",
                "longitude": 116.5212,
                "latitude": 39.9289,
                "details": {
                    "address": "北京市朝阳区朝阳北路101号",
                    "category": "landmark",
                    "district": "朝阳",
                    "landmark_id": "LM_005",
                    "latitude": 39.9289,
                    "longitude": 116.5212,
                    "name": "朝阳大悦城",
                    "nearby_subway": "青年路站",
                    "type": "shopping",
                    "type_name": "购物中心"
                }
            },
            {
                "id": "LM_011",
                "name": "朝阳公园",
                "category": "landmark",
                "district": "朝阳",
                "longitude": 116.4912,
                "latitude": 39.9512,
                "details": {
                    "address": "北京市朝阳区朝阳公园南路1号",
                    "category": "landmark",
                    "district": "朝阳",
                    "landmark_id": "LM_011",
                    "latitude": 39.9512,
                    "longitude": 116.4912,
                    "name": "朝阳公园",
                    "nearby_subway": "朝阳公园站",
                    "type": "park",
                    "type_name": "公园"
                }
            },
            {
                "id": "SS_030",
                "name": "朝阳门站",
                "category": "subway",
                "district": "东城",
                "longitude": 116.4389,
                "latitude": 39.9312,
                "details": {
                    "category": "subway",
                    "district": "东城",
                    "latitude": 39.9312,
                    "lines": [
                        "2号线",
                        "6号线"
                    ],
                    "longitude": 116.4389,
                    "name": "朝阳门站",
                    "station_id": "SS_030",
                    "type": "transfer"
                }
            }
        ]
    }
}


/api/landmarks/stats
{
    "code": 0,
    "message": "success",
    "data": {
        "by_category": {
            "company": 30,
            "landmark": 25,
            "subway": 50
        },
        "by_district": {
            "东城": 14,
            "丰台": 7,
            "大兴": 2,
            "房山": 2,
            "昌平": 2,
            "朝阳": 33,
            "海淀": 19,
            "西城": 23,
            "通州": 1,
            "顺义": 2
        },
        "total": 105
    }
}


/api/houses/HF_1
{
    "code": 0,
    "message": "success",
    "data": {
        "house_id": "HF_1",
        "community": "中国铁建原香汇",
        "district": "房山",
        "area": "房山城关",
        "address": "福宁街5号",
        "bedrooms": 1,
        "livingrooms": 1,
        "bathrooms": 1,
        "area_sqm": 43,
        "floor": "中层",
        "total_floors": 16,
        "orientation": "西北",
        "decoration": "精装",
        "price": 2250,
        "price_unit": "元/月",
        "rental_type": "整租",
        "property_type": "住宅",
        "utilities_type": "民水民电",
        "elevator": true,
        "subway": "燕房线",
        "subway_distance": 500,
        "subway_station": "房山城关站",
        "commute_to_xierqi": 79,
        "available_from": "2026-03-01",
        "listing_platform": "安居客",
        "listing_url": "https://bj.zu.anjuke.com/",
        "tags": [
            "精装修",
            "近地铁",
            "近商超",
            "有电梯",
            "小户型",
            "水电费另付",
            "无中介",
            "押二付一"
        ],
        "hidden_noise_level": "安静",
        "status": "available",
        "longitude": 116.1458,
        "latitude": 39.7322,
        "coordinate_system": "WGS84"
    }
}


/api/landmarks/LM_011 
{ "code": 0, "message": "success", "data": { "id": "LM_011", "name": "朝阳公园", "category": "landmark", "district": "朝阳", "longitude": 116.4912, "latitude": 39.9512, "details": { "address": "北京市朝阳区朝阳公园南路1号", "category": "landmark", "district": "朝阳", "landmark_id": "LM_011", "latitude": 39.9512, "longitude": 116.4912, "name": "朝阳公园", "nearby_subway": "朝阳公园站", "type": "park", "type_name": "公园" } } }


/api/houses/listings/HF_1 { "code": 0, "message": "success", "data": { "total": 3, "page": 1, "page_size": 3, "items": [ { "house_id": "HF_1", "community": "中国铁建原香汇", "district": "房山", "area": "房山城关", "address": "福宁街5号", "bedrooms": 1, "livingrooms": 1, "bathrooms": 1, "area_sqm": 43, "floor": "中层", "total_floors": 16, "orientation": "西北", "decoration": "精装", "price": 1755, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": true, "subway": "燕房线", "subway_distance": 500, "subway_station": "房山城关站", "commute_to_xierqi": 79, "available_from": "2026-03-01", "listing_platform": "58同城", "listing_url": "https://bj.58.com/zufang/pn2000001.shtml", "tags": [ "精装修", "近地铁", "近商超", "有电梯", "小户型", "免水电费", "无中介", "押一付一" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.1458, "latitude": 39.7322, "coordinate_system": "WGS84" }, { "house_id": "HF_1", "community": "中国铁建原香汇", "district": "房山", "area": "房山城关", "address": "福宁街5号", "bedrooms": 1, "livingrooms": 1, "bathrooms": 1, "area_sqm": 43, "floor": "中层", "total_floors": 16, "orientation": "西北", "decoration": "精装", "price": 2250, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": true, "subway": "燕房线", "subway_distance": 500, "subway_station": "房山城关站", "commute_to_xierqi": 79, "available_from": "2026-03-01", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "精装修", "近地铁", "近商超", "有电梯", "小户型", "水电费另付", "无中介", "押二付一" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.1458, "latitude": 39.7322, "coordinate_system": "WGS84" }, { "house_id": "HF_1", "community": "中国铁建原香汇", "district": "房山", "area": "房山城关", "address": "福宁街5号", "bedrooms": 1, "livingrooms": 1, "bathrooms": 1, "area_sqm": 43, "floor": "中层", "total_floors": 16, "orientation": "西北", "decoration": "精装", "price": 2070, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": true, "subway": "燕房线", "subway_distance": 500, "subway_station": "房山城关站", "commute_to_xierqi": 79, "available_from": "2026-03-01", "listing_platform": "链家", "listing_url": "https://bj.lianjia.com/zufang/BJ1000001.html", "tags": [ "精装修", "近地铁", "近商超", "有电梯", "小户型", "包水电费", "收中介费", "押二付一" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.1458, "latitude": 39.7322, "coordinate_system": "WGS84" } ] } }


/api/houses/by_community?community=建清园(南区) { "code": 0, "message": "success", "data": { "total": 1, "page": 1, "page_size": 1, "items": [ { "house_id": "HF_3", "community": "建清园(南区)", "district": "海淀", "area": "学院路", "address": "月泉路", "bedrooms": 2, "livingrooms": 1, "bathrooms": 1, "area_sqm": 85.7, "floor": "低层", "total_floors": 6, "orientation": "朝东", "decoration": "简装", "price": 7600, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": false, "subway": "昌平线", "subway_distance": 1200, "subway_station": "学院桥站", "commute_to_xierqi": 18, "available_from": "2026-03-05", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "采光好", "核心区", "学区房", "水电费另付", "中介费半月租", "押一付三" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.3456, "latitude": 39.9925, "coordinate_system": "WGS84" } ] } }


/api/houses//by_platform { "code": 0, "message": "success", "data": { "total": 1803, "page": 1, "page_size": 10, "items": [ { "house_id": "HF_1", "community": "中国铁建原香汇", "district": "房山", "area": "房山城关", "address": "福宁街5号", "bedrooms": 1, "livingrooms": 1, "bathrooms": 1, "area_sqm": 43, "floor": "中层", "total_floors": 16, "orientation": "西北", "decoration": "精装", "price": 2250, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": true, "subway": "燕房线", "subway_distance": 500, "subway_station": "房山城关站", "commute_to_xierqi": 79, "available_from": "2026-03-01", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "精装修", "近地铁", "近商超", "有电梯", "小户型", "水电费另付", "无中介", "押二付一" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.1458, "latitude": 39.7322, "coordinate_system": "WGS84" }, { "house_id": "HF_2", "community": "保利锦上(二期)", "district": "朝阳", "area": "垡头", "address": "孛兴街9号", "bedrooms": 2, "livingrooms": 1, "bathrooms": 1, "area_sqm": 68, "floor": "低层", "total_floors": 21, "orientation": "朝东", "decoration": "精装", "price": 10350, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": true, "subway": "7号线", "subway_distance": 600, "subway_station": "双合站", "commute_to_xierqi": 48, "available_from": "2026-02-20", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "精装修", "近地铁", "采光好", "有电梯", "核心区", "水电费另付", "中介费一月租", "押一付一" ], "hidden_noise_level": "中等", "status": "available", "longitude": 116.5103, "latitude": 39.8667, "coordinate_system": "WGS84" }, { "house_id": "HF_3", "community": "建清园(南区)", "district": "海淀", "area": "学院路", "address": "月泉路", "bedrooms": 2, "livingrooms": 1, "bathrooms": 1, "area_sqm": 85.7, "floor": "低层", "total_floors": 6, "orientation": "朝东", "decoration": "简装", "price": 7600, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": false, "subway": "昌平线", "subway_distance": 1200, "subway_station": "学院桥站", "commute_to_xierqi": 18, "available_from": "2026-03-05", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "采光好", "核心区", "学区房", "水电费另付", "中介费半月租", "押一付三" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.3456, "latitude": 39.9925, "coordinate_system": "WGS84" }, { "house_id": "HF_4", "community": "云龙家园", "district": "大兴", "area": "旧宫", "address": "得贤路", "bedrooms": 2, "livingrooms": 1, "bathrooms": 1, "area_sqm": 69.2, "floor": "中层", "total_floors": 6, "orientation": "朝南", "decoration": "精装", "price": 3800, "price_unit": "元/月", "rental_type": "整租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": false, "subway": "4号线大兴线", "subway_distance": 2000, "subway_station": "黄村西大街站", "commute_to_xierqi": 66, "available_from": "2026-02-18", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "精装修", "朝南", "采光好", "水电费另付", "无中介", "押一付一" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.4639, "latitude": 39.7958, "coordinate_system": "WGS84" },...]}}


/api/landmarks/F500_027 { "code": 0, "message": "success", "data": { "id": "F500_027", "name": "中信集团", "category": "company", "district": "朝阳", "longitude": 116.4612, "latitude": 39.9512, "details": { "address": "北京市朝阳区新源南路6号", "category": "company", "company_id": "F500_027", "district": "朝阳", "industry": "综合", "latitude": 39.9512, "longitude": 116.4612, "name": "中信集团", "name_en": "CITIC Group", "nearby_subway": "亮马桥站", "rank_2024": 71, "short_name": "中信" } } }


/api/houses/nearby_landmarks?community=建清园(南区) { "code": 0, "message": "success", "data": { "community": "建清园(南区)", "type": "", "total": 3, "items": [ { "landmark": { "id": "LM_024", "name": "五道口购物中心", "category": "landmark", "district": "海淀", "longitude": 116.3389, "latitude": 39.9956, "details": { "address": "北京市海淀区成府路35号", "category": "landmark", "district": "海淀", "landmark_id": "LM_024", "latitude": 39.9956, "longitude": 116.3389, "name": "五道口购物中心", "nearby_subway": "五道口站", "type": "shopping", "type_name": "购物中心" } }, "distance": 666.7721430070316 }, { "landmark": { "id": "LM_008", "name": "中关村广场", "category": "landmark", "district": "海淀", "longitude": 116.3189, "latitude": 39.9856, "details": { "address": "北京市海淀区中关村大街15号", "category": "landmark", "district": "海淀", "landmark_id": "LM_008", "latitude": 39.9856, "longitude": 116.3189, "name": "中关村广场", "nearby_subway": "中关村站", "type": "shopping", "type_name": "购物中心" } }, "distance": 2400.5879603877934 }, { "landmark": { "id": "LM_014", "name": "圆明园", "category": "landmark", "district": "海淀", "longitude": 116.3189, "latitude": 40.0012, "details": { "address": "北京市海淀区清华西路28号", "category": "landmark", "district": "海淀", "landmark_id": "LM_014", "latitude": 40.0012, "longitude": 116.3189, "name": "圆明园", "nearby_subway": "圆明园站", "type": "park", "type_name": "公园" } }, "distance": 2471.60489251106 } ] } }


/api/houses/nearby?landmark_id=F500_027 { "code": 0, "message": "success", "data": { "landmark": { "id": "F500_027", "name": "中信集团", "longitude": 116.4612, "latitude": 39.9512 }, "total": 46, "items": [ { "house_id": "HF_1005", "community": "锦绣里5区", "district": "朝阳", "area": "三元桥", "address": "三元桥路32号", "bedrooms": 3, "livingrooms": 1, "bathrooms": 1, "area_sqm": 17, "floor": "高层", "total_floors": 4, "orientation": "朝东", "decoration": "简装", "price": 2050, "price_unit": "元/月", "rental_type": "合租", "property_type": "公寓", "utilities_type": "商水商电", "elevator": false, "subway": "10号线", "subway_distance": 4773, "subway_station": "三元桥站", "commute_to_xierqi": 35, "available_from": "2026-02-17", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "合租", "小单间", "高楼层", "高层", "小户型", "核心区", "商住", "水电费另付", "中介费半月租", "押一付三" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.4598, "latitude": 39.9575, "coordinate_system": "WGS84", "distance_to_landmark": 710.6192151529347, "walking_distance": 923.804979698815, "walking_duration": 11 }, { "house_id": "HF_1973", "community": "恒基公馆4区", "district": "朝阳", "area": "三元桥", "address": "三元桥路31号", "bedrooms": 4, "livingrooms": 1, "bathrooms": 1, "area_sqm": 14, "floor": "中层", "total_floors": 18, "orientation": "南北", "decoration": "毛坯", "price": 1500, "price_unit": "元/月", "rental_type": "合租", "property_type": "住宅", "utilities_type": "民水民电", "elevator": false, "subway": "10号线", "subway_distance": 1709, "subway_station": "三元桥站", "commute_to_xierqi": 34, "available_from": "2026-03-19", "listing_platform": "安居客", "listing_url": "https://bj.zu.anjuke.com/", "tags": [ "合租", "小单间", "毛坯", "南北通透", "采光好", "小户型", "核心区", "免水电费", "无中介", "押一付三" ], "hidden_noise_level": "安静", "status": "available", "longitude": 116.4573, "latitude": 39.9581, "coordinate_system": "WGS84", "distance_to_landmark": 836.1640276939694, "walking_distance": 1087.0132360021603, "walking_duration": 13 },...]}}