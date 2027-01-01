import { app } from "../../scripts/app.js";

const NODE_NAME = "TextGenerateQwen2_1PE2PGS";
const PREFIX = "pgs-pe";

const FIXED_NODE_WIDTH = 420;
const FIXED_PANEL_WIDTH = 400;

const KEEP_WIDGETS = new Set(["llm", "image"]);

const MODE_OPTIONS = ["自动", "文生图", "图像编辑"];
const LANG_OPTIONS = ["自动", "中文", "英文"];

const SUBTASK_OPTIONS = [
    "自动判断",
    // 人像/人物
    "人像-写实摄影", "人像-二次元插画", "人像-3D数字人",
    // 风景/场景
    "风景-自然风光", "风景-城市建筑", "风景-幻想世界", "风景-室内空间",
    // 产品/商业
    "产品-电商主图", "产品-产品渲染", "产品-包装展示", "产品-细分行业",
    // 海报/排版
    "海报-商业促销", "海报-文化娱乐", "海报-企业宣传",
    // 信息图/图表
    "信息图-数据可视化", "信息图-结构图解", "信息图-流程导图",
    // 图标/Logo
    "图标-App图标", "图标-品牌Logo", "图标-矢量插画",
    // 界面/UI
    "界面-移动端", "界面-网页端", "界面-游戏UI",
    // 文字设计
    "文字-字体设计", "文字-特效文字", "文字-文字排版",
    // 设计素材/元素
    "素材-人物物品抠图", "素材-特效元素", "素材-贴纸", "素材-透明底",
    // 概念艺术/设定
    "概念-角色设定", "概念-场景氛围", "概念-道具载具",
    "概念-故事板",
    // 3D资产
    "3D-单资产", "3D-游戏资产",
    // 3D 资产块（新增）
    "3D-载具", "3D-宇宙飞船", "3D-武器",
    "3D-地形岩石", "3D-植物", "3D-建筑",
    // 3D 角色设计表（T2I）
    "3D-角色表-特写+三视图", "3D-角色表-双特写+三视图",
    "3D-角色表-三视图A-Pose", "3D-角色表-三视图T-Pose",
    "3D-角色表-四视图T-Pose",
    // 3D 角色设定表（Edit，新增）
    "3D-角色设定-特写+三视图", "3D-角色设定-双特写+三视图",
    "3D-角色设定-三视图A-Pose", "3D-角色设定-三视图T-Pose",
    "3D-角色设定-四视图T-Pose",
    // 图像编辑
    "人物-属性", "人物-物件改色", "人物-配饰-添加", "人物-配饰-移除", "人物-配饰-替换",
    "人物-手持物-添加", "人物-手持物-移除", "人物-姿态",
    "物体-添加", "物体-移除", "物体-替换",
    "文字-添加", "文字-移除", "文字-替换",
    "全局-背景", "全局-光照", "全局-风格", "全局-画质", "全局-视角",
    "多图-角色互动", "多图-表情迁移", "多图-姿势迁移", "多图-换配饰",
    "多图-换装", "多图-场景合成", "多图-参考融合", "多图-换脸",
    "多图-分镜故事板",
    "多图-换背景", "多图-合影生成",
    "画幅-扩图", "画幅-全景", "画幅-三视图",
    "抠图-透明底",
    "3D-部件修复",
    "3D-转身表",
    "3D-道具转身表",
    "3D-角色拆件",
    "3D-场景拆件",
];

const T2I_ONLY_TASKS = [
    "人像-写实摄影", "人像-二次元插画", "人像-3D数字人",
    "风景-自然风光", "风景-城市建筑", "风景-幻想世界", "风景-室内空间",
    "产品-电商主图", "产品-产品渲染", "产品-包装展示", "产品-细分行业",
    "海报-商业促销", "海报-文化娱乐", "海报-企业宣传",
    "信息图-数据可视化", "信息图-结构图解", "信息图-流程导图",
    "图标-App图标", "图标-品牌Logo", "图标-矢量插画",
    "界面-移动端", "界面-网页端", "界面-游戏UI",
    "文字-字体设计", "文字-特效文字", "文字-文字排版",
    "素材-人物物品抠图", "素材-特效元素", "素材-贴纸", "素材-透明底",
    "概念-角色设定", "概念-场景氛围", "概念-道具载具",
    "概念-故事板",
    "3D-单资产", "3D-游戏资产",
    "3D-载具", "3D-宇宙飞船", "3D-武器",
    "3D-地形岩石", "3D-植物", "3D-建筑",
    "3D-角色表-特写+三视图", "3D-角色表-双特写+三视图",
    "3D-角色表-三视图A-Pose", "3D-角色表-三视图T-Pose",
    "3D-角色表-四视图T-Pose",
];

const TOGGLES = [
    ["upload_fewshot",   "上传示例", true,  "使用内置的高质量示例引导模型输出格式，强烈建议保持开启"],
    ["self_reflect",     "自动纠错", true,  "第一次输出不合格时自动重跑一次，合格时零成本"],
    ["role_play",        "角色扮演", false, "在 system prompt 前加一段专家身份声明"],
    ["chain_of_thought", "思维链",   false, "允许模型先在 thinking 字段里推理再输出（与硬严格互斥）"],
    ["concise_output",   "精简输出", false, "压缩到 150 词以内（仅 edit 模式生效，T2I 自动忽略）"],
    ["strict_schema",    "硬严格",   false, "用 schema 强制约束 JSON（与思维链互斥，部分后端不支持）"],
];

function filterSubtasks(mode) {
    if (mode === "文生图") {
        return SUBTASK_OPTIONS.filter(o => o === "自动判断" || T2I_ONLY_TASKS.includes(o));
    }
    if (mode === "图像编辑") {
        return SUBTASK_OPTIONS.filter(o => o === "自动判断" || !T2I_ONLY_TASKS.includes(o));
    }
    return SUBTASK_OPTIONS;
}

function groupOptions(options) {
    const groups = {};
    for (const o of options) {
        if (o === "自动判断") {
            (groups[""] ||= []).push(o);
            continue;
        }
        const parts = o.split("-");
        const prefix = parts.length > 1 ? parts[0] : "其他";
        (groups[prefix] ||= []).push(o);
    }
    return groups;
}

function findWidget(node, name) {
    return (node.widgets || []).find((w) => w.name === name);
}

function hideWidget(w) {
    if (!w) return;
    w.hidden = true;
    w.type = "hidden";
    w.computeSize = () => [0, -4];
    w.draw = () => {};
    if (w.options) { w.options.hidden = true; w.options.display = "none"; }
    const el = w.element || w.inputEl || w.textareaEl || w.widgetEl;
    if (el && el.style) {
        el.style.display = "none"; el.style.height = "0px";
        el.style.padding = "0"; el.style.margin = "0"; el.hidden = true;
    }
}

function setWidgetValue(node, w, value) {
    if (!w) return;
    w.value = value;
    try { w.callback?.(value); } catch (e) {}
    if (w.element) { try { w.element.value = value; } catch (e) {} }
    const idx = node.widgets?.indexOf(w) ?? -1;
    if (idx >= 0) {
        node.widgets_values ??= [];
        node.widgets_values[idx] = value;
    }
    node.setDirtyCanvas?.(true, true);
}

function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
}

function injectStyles() {
    if (document.getElementById(`${PREFIX}-styles`)) return;
    const style = document.createElement("style");
    style.id = `${PREFIX}-styles`;
    style.textContent = `
        .${PREFIX}__root {
            box-sizing: border-box;
            width: ${FIXED_PANEL_WIDTH}px;
            padding: 10px;
            display: flex;
            flex-direction: column;
            gap: 8px;
            color: #e4e4e7;
            font-family: ui-sans-serif, system-ui, "Microsoft YaHei", sans-serif;
            font-size: 12px;
            background: #18181b;
            border-radius: 6px;
        }
        .${PREFIX}__header {
            font-weight: 700;
            font-size: 14px;
            color: #f43f5e;
            padding-bottom: 6px;
            border-bottom: 1px solid #2a2a2e;
        }
        .${PREFIX}__row {
            display: flex;
            align-items: center;
            gap: 8px;
            min-width: 0;
        }
        .${PREFIX}__label {
            font-size: 11px;
            color: #a1a1aa;
            margin-bottom: 4px;
        }
        .${PREFIX}__label-sm {
            font-size: 10px;
            color: #71717a;
            width: 76px;
            flex-shrink: 0;
        }
        .${PREFIX}__select, .${PREFIX}__input {
            flex: 1;
            min-width: 0;
            background: #0a0a0b;
            color: #e4e4e7;
            border: 1px solid #52525b;
            border-radius: 4px;
            padding: 4px 6px;
            font-size: 11px;
            outline: none;
            box-sizing: border-box;
        }
        .${PREFIX}__select:focus, .${PREFIX}__input:focus { border-color: #f43f5e; }
        .${PREFIX}__textarea {
            box-sizing: border-box;
            width: 100%;
            min-height: 80px;
            max-height: 200px;
            resize: vertical;
            background: #0a0a0b;
            color: #e4e4e7;
            border: 1px solid #52525b;
            border-radius: 4px;
            padding: 6px 8px;
            font-size: 12px;
            font-family: inherit;
            outline: none;
        }
        .${PREFIX}__textarea:focus { border-color: #f43f5e; }
        .${PREFIX}__toggles {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 6px 10px;
            padding: 8px 10px;
            background: #1f1f23;
            border-radius: 6px;
            border-left: 3px solid #f43f5e;
        }
        .${PREFIX}__toggle {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 11px;
            color: #c8c9d0;
            user-select: none;
            cursor: pointer;
        }
        .${PREFIX}__toggle input[type="checkbox"] {
            width: 14px;
            height: 14px;
            accent-color: #f43f5e;
            cursor: pointer;
            flex-shrink: 0;
            margin: 0;
        }
        .${PREFIX}__toggle:hover { color: #e4e4e7; }
        .${PREFIX}__adv-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 6px 8px;
            background: #27272a;
            border: 1px solid #3f3f46;
            border-radius: 4px;
            cursor: pointer;
            user-select: none;
            font-size: 11px;
            color: #a1a1aa;
        }
        .${PREFIX}__adv-header:hover { background: #2f2f33; }
        .${PREFIX}__adv-body {
            display: flex;
            flex-direction: column;
            gap: 6px;
            padding: 8px;
            background: #1a1a1d;
            border: 1px solid #3f3f46;
            border-top: none;
            border-radius: 0 0 4px 4px;
        }
    `;
    document.head.appendChild(style);
}

function buildRow(label, control) {
    const row = el("div", `${PREFIX}__row`);
    row.append(el("span", `${PREFIX}__label-sm`, label), control);
    return row;
}

function buildSelect(options, value, onChange) {
    const sel = document.createElement("select");
    sel.className = `${PREFIX}__select`;
    for (const o of options) {
        const opt = document.createElement("option");
        opt.value = o;
        opt.textContent = o;
        sel.appendChild(opt);
    }
    sel.value = value;
    sel.addEventListener("change", () => onChange(sel.value));
    return sel;
}

function rebuildSubtaskSelect(sel, subtasks, currentValue) {
    sel.innerHTML = "";
    const groups = groupOptions(subtasks);
    for (const [prefix, items] of Object.entries(groups)) {
        let parent = sel;
        if (prefix) {
            parent = document.createElement("optgroup");
            parent.label = prefix;
            sel.appendChild(parent);
        }
        for (const o of items) {
            const opt = document.createElement("option");
            opt.value = o;
            opt.textContent = o;
            parent.appendChild(opt);
        }
    }
    const next = subtasks.includes(currentValue) ? currentValue : "自动判断";
    sel.value = next;
    return next;
}

function buildNumberRow(label, widget, min, max, step, isFloat, node) {
    const inp = document.createElement("input");
    inp.type = "number";
    inp.className = `${PREFIX}__input`;
    inp.min = min; inp.max = max; inp.step = step;
    inp.value = widget.value;
    inp.addEventListener("input", () => {
        const v = isFloat ? parseFloat(inp.value) : parseInt(inp.value, 10);
        if (Number.isFinite(v)) setWidgetValue(node, widget, v);
    });
    inp.addEventListener("keydown", (e) => e.stopPropagation());
    inp.addEventListener("keyup", (e) => e.stopPropagation());
    return buildRow(label, inp);
}

function setupUI(node) {
    if (node.__pgsPEUIReady) return;
    injectStyles();
    node.__pgsPEUIReady = true;

    const wMode = findWidget(node, "mode");
    const wLang = findWidget(node, "language");
    const wSub = findWidget(node, "subtask");
    const wPrompt = findWidget(node, "prompt");
    const wMax = findWidget(node, "max_new_tokens");
    const wTemp = findWidget(node, "temperature");
    const wSeed = findWidget(node, "seed");

    if (!wMode || !wPrompt) {
        console.warn("[PGS PE2.0] 缺少关键 widget，跳过 UI 构建");
        return;
    }

    for (const w of [...(node.widgets || [])]) {
        if (!KEEP_WIDGETS.has(w.name)) hideWidget(w);
    }

    const mount = el("div", `${PREFIX}__root`);
    mount.append(el("div", `${PREFIX}__header`, "Qwen2.1 PE 2.0 提示词增强"));

    const langSel = buildSelect(LANG_OPTIONS, wLang?.value || "自动", (v) => {
        setWidgetValue(node, wLang, v);
    });
    mount.append(buildRow("语言", langSel));

    const subSel = document.createElement("select");
    subSel.className = `${PREFIX}__select`;
    subSel.addEventListener("change", () => {
        setWidgetValue(node, wSub, subSel.value);
    });

    const modeSel = buildSelect(MODE_OPTIONS, wMode.value || "自动", (v) => {
        setWidgetValue(node, wMode, v);
        const filtered = filterSubtasks(v);
        const currentSub = wSub?.value || "自动判断";
        const nextSub = rebuildSubtaskSelect(subSel, filtered, currentSub);
        if (nextSub !== currentSub) setWidgetValue(node, wSub, nextSub);
        updateNodeHeight();
    });
    mount.append(buildRow("模式", modeSel));

    {
        const filtered = filterSubtasks(wMode.value || "自动");
        const currentSub = wSub?.value || "自动判断";
        const nextSub = rebuildSubtaskSelect(subSel, filtered, currentSub);
        if (nextSub !== currentSub) setWidgetValue(node, wSub, nextSub);
    }
    mount.append(buildRow("子任务", subSel));

    mount.append(el("div", `${PREFIX}__label`, "提示词"));
    const promptArea = document.createElement("textarea");
    promptArea.className = `${PREFIX}__textarea`;
    promptArea.value = wPrompt.value || "";
    promptArea.placeholder = "输入提示词或编辑指令...";
    promptArea.addEventListener("input", () => setWidgetValue(node, wPrompt, promptArea.value));
    ["keydown", "keyup", "keypress", "paste"].forEach((ev) =>
        promptArea.addEventListener(ev, (e) => e.stopPropagation())
    );
    mount.append(promptArea);

    const toggleGrid = el("div", `${PREFIX}__toggles`);
    const toggleBoxes = new Map();
    for (const [name, label, defVal, tooltip] of TOGGLES) {
        const w = findWidget(node, name);
        const wrap = el("label", `${PREFIX}__toggle`);
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = w ? (w.value !== false) : defVal;
        cb.addEventListener("change", () => {
            setWidgetValue(node, w, cb.checked);
        });
        wrap.append(cb, document.createTextNode(label));
        if (tooltip) wrap.title = tooltip;
        toggleGrid.append(wrap);
        if (w) toggleBoxes.set(name, cb);
    }
    mount.append(toggleGrid);

    const advHeader = el("div", `${PREFIX}__adv-header`);
    advHeader.innerHTML = "<span>▶ 高级选项</span>";
    const advBody = el("div", `${PREFIX}__adv-body`);
    advBody.style.display = "none";
    advBody.append(
        buildNumberRow("最大生成长度", wMax, 128, 8192, 128, false, node),
        buildNumberRow("温度", wTemp, 0.01, 2.0, 0.05, true, node),
        buildNumberRow("随机种子", wSeed, 0, 0xffffffffffffffff, 1, false, node),
    );
    mount.append(advHeader, advBody);

    const domWidget = node.addDOMWidget("pgs_pe_ui", "div", mount, {
        serialize: false, hideOnZoom: false,
        getHeight: () => mount.scrollHeight,
    });
    domWidget.computeSize = () => [FIXED_NODE_WIDTH, mount.scrollHeight];

    const idx = node.widgets.indexOf(domWidget);
    if (idx > 0) {
        node.widgets.splice(idx, 1);
        node.widgets.unshift(domWidget);
    }

    ["pointerdown", "mousedown", "mouseup", "click", "dblclick", "wheel"].forEach((ev) =>
        mount.addEventListener(ev, (e) => e.stopPropagation())
    );

    const updateNodeHeight = () => {
        if (typeof node.computeSize === "function" && typeof node.setSize === "function") {
            const s = node.computeSize();
            node.setSize([FIXED_NODE_WIDTH, s[1]]);
        } else if (node.size) {
            node.size[0] = FIXED_NODE_WIDTH;
            node.size[1] = mount.scrollHeight;
        }
        node.setDirtyCanvas?.(true, true);
        node.graph?.setDirtyCanvas?.(true, true);
    };

    const invalidateWidgetSize = () => {
        if (domWidget) {
            if (domWidget.computedHeight) domWidget.computedHeight = null;
            if (domWidget._size) domWidget._size[1] = null;
            domWidget._cached_size = undefined;
        }
        node.setDirtyCanvas?.(true, true);
    };

    advHeader.addEventListener("click", (e) => {
        e.stopPropagation();
        e.preventDefault?.();
        const open = advBody.style.display !== "none";
        advBody.style.display = open ? "none" : "flex";
        advHeader.querySelector("span").textContent = (open ? "▶" : "▼") + " 高级选项";
        updateNodeHeight();
        queueMicrotask(() => { invalidateWidgetSize(); updateNodeHeight(); });
        requestAnimationFrame(() => {
            invalidateWidgetSize(); updateNodeHeight();
            setTimeout(updateNodeHeight, 80);
        });
    });

    mount.addEventListener("mouseenter", () => requestAnimationFrame(updateNodeHeight));
    mount.addEventListener("mouseleave", () => requestAnimationFrame(updateNodeHeight));

    const origResize = node.onResize;
    node.onResize = function () {
        if (this.size) this.size[0] = FIXED_NODE_WIDTH;
        node.setDirtyCanvas?.(true, true);
        return origResize?.apply(this, arguments);
    };

    function syncFromWidgets() {
        modeSel.value = wMode.value || "自动";
        langSel.value = wLang?.value || "自动";
        const filtered = filterSubtasks(modeSel.value);
        const nextSub = rebuildSubtaskSelect(subSel, filtered, wSub?.value || "自动判断");
        if (nextSub !== (wSub?.value || "")) {
            setWidgetValue(node, wSub, nextSub);
        }
        for (const [name, cb] of toggleBoxes) {
            const w = findWidget(node, name);
            if (w) cb.checked = w.value !== false;
        }
        if (promptArea.value !== wPrompt.value) {
            promptArea.value = wPrompt.value || "";
        }
        updateNodeHeight();
    }

    const origConfigure = node.onConfigure;
    node.onConfigure = function () {
        const r = origConfigure?.apply(this, arguments);
        setTimeout(() => {
            for (const w of [...(this.widgets || [])]) {
                if (!KEEP_WIDGETS.has(w.name) && w.name !== "pgs_pe_ui") {
                    hideWidget(w);
                }
            }
            syncFromWidgets();
            invalidateWidgetSize();
            updateNodeHeight();
        }, 0);
        return r;
    };

    syncFromWidgets();

    if (node.size) node.size[0] = FIXED_NODE_WIDTH;
    if (typeof node.setSize === "function") {
        node.setSize([FIXED_NODE_WIDTH, node.size?.[1] || 460]);
    }
}

app.registerExtension({
    name: "PGS.Qwen2.1PE2.UI",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (String(nodeData?.name || "") !== NODE_NAME) return;
        const orig = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = orig?.apply(this, arguments);
            try { setupUI(this); }
            catch (e) { console.error("[PGS PE2.0] UI 初始化失败：", e); }
            return r;
        };
    },
});