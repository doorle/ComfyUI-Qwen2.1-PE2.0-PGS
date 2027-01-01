#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""路由层：语言分流 + 意图澄清 + 子任务路由。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def pick_template(user_prompt: str, user_locale: str = "") -> str:
    if user_locale in ("zh", "en"):
        return user_locale
    if not user_prompt:
        return "en"
    zh = sum(1 for c in user_prompt if "\u4e00" <= c <= "\u9fff")
    return "zh" if zh / max(len(user_prompt), 1) > 0.3 else "en"


# ---------------------------------------------------------------------------
# 文生图路由：全部指向拆分后的新任务名
# ---------------------------------------------------------------------------
T2I_ROUTES = [
    # ===== 3D 资产块（最具体，必须排最前）=====
    (("载具", "车辆", "汽车", "卡车", "坦克", "装甲车", "摩托车", "vehicle", "car", "truck", "tank", "suv", "motorcycle"),
     "asset/vehicle"),
    (("宇宙飞船", "星舰", "飞船", "航天器", "母舰", "巡洋舰", "穿梭机", "spacecraft", "spaceship", "starship", "shuttle", "cruiser"),
     "asset/spacecraft"),
    (("武器", "枪械", "步枪", "手枪", "狙击", "霰弹", "能量枪", "weapon", "gun", "rifle", "pistol", "sniper", "blaster"),
     "asset/weapon"),
    (("石头", "岩层", "巨石", "悬崖", "封边石", "地形", "玄武岩", "花岗岩", "rock", "boulder", "cliff", "terrain", "granite", "basalt"),
     "asset/terrain_rock"),
    (("植物", "树木", "植被", "灌木", "藤蔓", "蕨", "foliage", "tree", "plant", "shrub", "vine"),
     "asset/foliage"),
    (("建筑", "房屋", "楼层", "立面", "architecture", "building", "house", "facade", "structure"),
     "asset/architecture"),

    # ===== 3D 角色设计表（最具体，必须排最前）=====
    (("特写.*三视图", "左特写右三视图", "左边特写", "特写加三视图", "closeup.*turnaround"), "threed_sheet_closeup3"),
    (("双特写", "两张特写", "两个特写", "dual closeup", "two closeup"), "threed_sheet_dualcloseup"),
    (("四视图.*t.?pose", "t.?pose.*四视图", "四视图.*tpose", "quad.*tpose", "四视图.*平举"), "threed_sheet_tpose4"),
    (("三视图.*t.?pose", "t.?pose.*三视图", "tpose.*turnaround", "建模三视图", "建模.*平举", "三视图.*平举"), "threed_sheet_tpose3"),
    (("三视图.*a.?pose", "a.?pose.*三视图", "三视图", "角色参考表", "角色设计表", "角色设定表", "turnaround", "character sheet", "character reference"), "threed_sheet_apose3"),

    # 人像
    (("二次元", "anime", "动漫风", "动漫"), "portrait_anime"),
    (("3d数字人", "3d人像", "写实3d", "数字人"), "portrait_3d"),
    ((
        "人像", "portrait", "写真", "肖像", "人物照", "人物肖像",
        "半身", "全身照", "大头照", "证件照", "职业照", "形象照",
        "空姐", "空少", "护士", "医生", "警察", "消防员", "军人",
        "学生", "老师", "教师", "律师", "模特", "演员", "歌手",
        "厨师", "服务员", "快递员", "程序员", "白领", "老板",
        "爷爷", "奶奶", "老人", "儿童", "男孩", "女孩", "少年", "少女",
        "男性", "女性", "男人", "女人", "男生", "女生",
    ), "portrait_realistic"),

    # 风景
    (("室内", "interior", "房间", "家装", "卧室", "客厅", "办公室"), "scene_interior"),
    (("幻想", "fantasy", "奇幻", "仙境", "异世界", "异星"), "scene_fantasy"),
    (("城市", "city", "都市", "赛博朋克城市", "街道"), "scene_city"),
    (("风景", "scene", "自然", "landscape", "山水", "雪山", "海边", "森林"), "scene_nature"),

    # 产品
    (("电商", "ecommerce", "主图", "白底图", "商品主图"), "product_ecommerce"),
    (("包装", "packaging", "礼盒", "包装袋"), "product_packaging"),
    (("产品渲染", "render", "3d产品", "产品3d"), "product_render"),
    (("产品", "product", "静物", "商品图", "商品"), "product_industry"),

    # 海报
    (("促销", "promotion", "大促", "电商海报", "开业"), "poster_commercial"),
    (("电影海报", "游戏海报", "娱乐海报", "音乐节", "演唱会", "展览海报"), "poster_entertainment"),
    (("企业海报", "招聘", "年报", "发布会", "宣传海报"), "poster_corporate"),

    # 信息图
    (("数据可视", "chart", "图表", "柱状图", "折线图", "饼图"), "infographic_data"),
    (("结构图解", "结构图", "拆解图", "剖面", "解剖"), "infographic_structure"),
    (("流程图", "流程导图", "思维导图", "时间线"), "infographic_flow"),

    # 图标
    (("app图标", "ui图标", "线性图标", "面性图标", "设置图标"), "icon_app"),
    (("logo", "logo设计", "徽章", "品牌", "商标"), "icon_logo"),
    (("矢量插画", "vector", "等距", "isometric", "扁平插画"), "icon_vector"),

    # 界面
    (("移动端", "app界面", "小程序", "h5", "手机界面"), "ui_mobile"),
    (("网页", "web", "官网", "着陆页", "后台", "仪表盘"), "ui_web"),
    (("游戏ui", "游戏界面", "hud", "技能栏", "游戏hud"), "ui_game"),

    # 文字
    (("字体设计", "艺术字", "3d字", "霓虹字", "金属字", "书法字"), "text_font"),
    (("特效文字", "火焰字", "冰块字", "流体字", "植物字"), "text_effect"),
    (("文字排版", "杂志封面", "书籍装帧", "标语", "排版"), "text_layout"),

    # 素材
    (("透明底", "透明背景", "alpha", "rgba", "transparent"), "transparent"),
    (("抠图", "cutout", "提取主体", "绿幕", "白底素材"), "asset_cutout"),
    (("特效元素", "光效", "烟雾", "水花", "魔法光效"), "asset_effect"),
    (("贴纸", "sticker", "表情包", "emoji"), "asset_sticker"),

    # 概念
    (("角色设定", "角色设计", "四视图", "设定表", "character sheet"), "concept_character"),
    (("场景氛围", "场景概念", "氛围图", "世界观场景"), "concept_scene"),
    (("分镜", "故事板", "storyboard", "多格", "漫画格", "九宫格"), "concept_storyboard"),
    (("道具载具", "武器设计", "载具设计", "道具设计", "prop design"), "concept_prop"),

    # 3D
    # (("多视图", "multiview", "orthographic", "正射", "四视图3d"), "threed_multiview"),  # 已废弃
    (("游戏资产", "game asset", "游戏道具资产", "游戏角色资产"), "threed_game"),
    (("3d资产", "3d资产参考", "资产参考", "asset", "3d参考"), "threed_single"),
]


# ---------------------------------------------------------------------------
# 图像编辑路由
# ---------------------------------------------------------------------------
EDIT_ROUTES = [
    # ===== 3D 角色设定表（基于参考图，最具体，必须排最前）=====
    (("特写.*三视图", "左特写右三视图", "左边特写", "特写加三视图"), "3d/setting_closeup3"),
    (("双特写", "两张特写", "两个特写"), "3d/setting_dualcloseup"),
    (("四视图.*t.?pose", "t.?pose.*四视图", "四视图.*平举"), "3d/setting_tpose4"),
    (("三视图.*t.?pose", "t.?pose.*三视图", "tpose.*turnaround", "建模三视图"), "3d/setting_tpose3"),
    (("三视图.*a.?pose", "a.?pose.*三视图", "角色参考表", "角色设计表", "角色设定表"), "3d/setting_apose3"),

    (("扩图", "延伸", "outpaint", "extend"), "transform/outpaint"),
    (("全景", "panorama", "vr", "360"), "transform/panorama"),
    (("三视图", "四视图", "多视图", "多宫格", "多角度", "角色设定", "角色表", "角色设计", "multiview", "grid", "storyboard", "分镜", "character sheet", "character design", "four-view", "three-view", "reference sheet"), "transform/multiview_grid"),
    (("修复道具", "局部修复", "补全部件", "部件重绘", "重绘局部", "part repair", "prop repair"), "3d/part_repair"),
    (("转身表", "turnaround", "character sheet", "orthographic"), "3d/turnaround_sheet"),
    (("道具转身", "物品转身", "prop turnaround", "weapon turnaround"), "3d/prop_turnaround"),
    (("角色拆", "装备拆", "拆件", "拆解装备", "equipment breakdown", "character breakdown"), "3d/character_breakdown"),
    (("场景拆", "资产拆", "模块化资产", "scene breakdown", "modular asset"), "3d/scene_breakdown"),
    (("抠图", "抠出来", "去背景", "提取主体", "cutout", "remove background", "extract subject"), "transparent/cutout"),
    (("分镜", "故事板", "storyboard", "多格", "漫画格", "九宫格", "多镜头"), "multi/storyboard"),
    (("拥抱", "握手", "背靠背", "对视", "搭肩", "牵手", "互动"), "multi/interaction_scene"),
    (("表情迁移", "做这个表情", "做出.*表情", "expression transfer"), "multi/expression_transfer"),
    (("姿势迁移", "摆.*姿势", "动作迁移", "pose transfer"), "multi/pose_transfer"),
    (("换.*帽", "换.*项链", "换.*眼镜", "换.*耳环", "replace.*accessory"), "multi/accessory_replace"),
    (("穿.*外套", "穿.*鞋", "穿.*裤", "穿.*裙", "outfit", "dress.*with"), "multi/outfit_compose"),
    (("合影", "合照", "一起变老", "group photo"), "multi/scene_gen"),
    (("头发", "发色", "发型", "表情", "肤色", "年龄", "hair", "smile", "skin"), "person/attribute"),
    (("加.*项链", "加.*帽", "加.*眼镜", "加.*耳环", "add.*glasses", "add.*hat"), "person/accessory_add"),
    (("去掉.*项链", "去掉.*帽", "去掉.*眼镜", "remove.*hat", "remove.*glasses"), "person/accessory_remove"),
    (("换.*项链", "换.*帽", "换.*眼镜", "swap.*watch"), "person/accessory_replace"),
    (("手.*加", "拿.*杯", "hold.*phone", "拿.*书"), "person/holding_add"),
    (("去掉.*手里", "remove.*hand", "拿掉.*嘴里"), "person/holding_remove"),
    (("坐.*站", "正脸.*侧", "抬手", "转头", "pose", "姿态"), "person/pose"),
    (("加.*桌", "加.*杯子", "add.*cat", "加.*鸟"), "object/add"),
    (("去掉.*路人", "去水印", "清理.*桌", "remove.*watermark"), "object/remove"),
    (("换.*杯", "换.*沙发", "replace.*cat", "replace.*dog"), "object/replace"),
    (("加.*标题", "加.*文字", "add.*caption"), "text/add"),
    (("去掉.*字", "删.*标题", "remove.*subtitle"), "text/remove"),
    (("改.*标题", "改.*日期", "change.*sign", "改成.*文字"), "text/replace"),
    (("换背景", "替换背景", "replace background"), "global/background"),
    (("打光", "光照", "补光", "lighting"), "global/lighting"),
    (("风格", "画风", "style", "水彩", "油画", "anime"), "global/style"),
    (("变清晰", "修复", "上色", "upscale", "restore", "quality"), "global/quality"),
    (("视角", "俯视", "仰视", "camera angle", "viewpoint"), "global/viewpoint"),
]


def rule_route(prompt: str, n_images: int) -> tuple[str, str]:
    p = prompt.lower()
    if n_images == 0:
        for keys, sub in T2I_ROUTES:
            if any(re.search(k, p) for k in keys):
                return "t2i", sub
        # 兜底：走写实人像，覆盖面最广
        # 若输入含明显"风景/建筑/室内"线索，仍走场景类
        if any(k in p for k in ("景", "建筑", "室内", "房", "山", "海", "城市", "森林")):
            return "t2i", "scene_nature"
        return "t2i", "portrait_realistic"
    for keys, sub in EDIT_ROUTES:
        if any(re.search(k, p) for k in keys):
            return "edit", sub
    if n_images == 1:
        return "edit", "person/attribute"
    return "edit", "multi/scene_gen"


def llm_route(router_llm, user_prompt: str, image_uris: list[str],
              routing_dir: str = "routing") -> dict[str, Any]:
    routing_prompt = Path(routing_dir, "edit_router.txt").read_text(encoding="utf-8")
    content = [{"type": "image_url", "image_url": {"url": u}} for u in image_uris]
    content.append({"type": "text", "text": user_prompt})
    messages = [
        {"role": "system", "content": routing_prompt},
        {"role": "user", "content": content},
    ]
    resp = router_llm.chat(messages, response_format={"type": "json_object"})
    return json.loads(resp)