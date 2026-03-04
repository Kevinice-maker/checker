import json
import os
from openai import OpenAI

# ──────────────────────────────────────────────────────────────
# 各品类"关键参数"清单，LLM 会据此判断参数完整性。
# 新增品类时直接在此字典中追加 key-value 即可。
# ──────────────────────────────────────────────────────────────
CATEGORY_KEY_PARAMS = {
    "手机": [
        "处理器/芯片型号",
        "运行内存（RAM）",
        "存储容量（ROM）",
        "主摄像头像素",
        "电池容量（mAh）",
        "屏幕尺寸及分辨率",
        "操作系统（如鸿蒙/Android/iOS）",
        "网络制式（5G/4G）",
        "充电功率（W）",
        "机身颜色",
    ],
    "平板": [
        "处理器/芯片型号",
        "运行内存（RAM）",
        "存储容量（ROM）",
        "屏幕尺寸及分辨率",
        "电池容量（mAh）",
        "操作系统",
        "充电功率（W）",
        "是否支持蜂窝网络/Wi-Fi规格",
    ],
    "电脑": [
        "处理器型号（CPU）",
        "显卡型号（GPU）",
        "运行内存（RAM）",
        "存储容量（SSD/HDD）",
        "屏幕尺寸及分辨率",
        "电池容量/续航",
        "操作系统",
        "重量",
        "接口类型",
    ],
    "耳机": [
        "佩戴方式（入耳/头戴/颈挂）",
        "连接方式（有线/无线蓝牙版本）",
        "主动降噪（是/否）",
        "电池续航",
        "频响范围",
        "阻抗（有线款）",
    ],
    "手表": [
        "屏幕尺寸及类型",
        "电池续航",
        "防水等级",
        "支持的健康监测功能（心率/血氧/血压等）",
        "兼容系统（iOS/鸿蒙/Android）",
        "通信能力（蓝牙/NFC/eSIM/独立通话）",
    ],
    "音响": [
        "喇叭单元数量及功率",
        "频响范围",
        "网络连接（Wi-Fi/蓝牙版本）",
        "支持的音频格式/协议（LDAC/AAC等）",
        "尺寸及重量",
        "支持的语音助手",
    ],
    "智能门锁": [
        "解锁方式（指纹/密码/刷卡/人脸/钥匙）",
        "适用门厚范围",
        "电池规格及续航",
        "防护等级（防水/防尘/防撬）",
        "联网方式（Wi-Fi/蓝牙/Zigbee）",
        "安全认证",
    ],
    "智慧屏": [
        "屏幕尺寸及分辨率",
        "面板类型（OLED/QLED/LCD等）",
        "刷新率（Hz）",
        "操作系统",
        "处理器/芯片",
        "音响功率",
        "接口类型（HDMI/USB等）",
    ],
    "路由器": [
        "Wi-Fi标准（Wi-Fi 6/6E/7）",
        "最大速率（Mbps/Gbps）",
        "频段数量（单/双/三频）",
        "天线数量",
        "有线端口数量及规格（千兆/万兆）",
    ],
    "存储": [
        "存储类型（SSD/HDD/U盘/内存卡）",
        "容量（GB/TB）",
        "接口类型（USB/NVMe/SATA等）",
        "读写速度",
        "兼容性",
    ],
    "手机壳": [
        "适用机型",
        "材质",
        "保护等级/防摔描述",
    ],
    "电源线": [
        "接口类型（USB-C/Lightning等）",
        "线缆长度",
        "最大充电功率（W）",
    ],
    "表带": [
        "适用表款/表径",
        "材质",
        "表扣类型",
    ],
    "鼠标": [
        "连接方式（有线/蓝牙/2.4G）",
        "DPI范围",
        "按键数量",
        "电池续航/供电方式",
    ],
    "手写笔": [
        "适用设备/兼容型号",
        "连接方式/配对方式",
        "压感级数",
        "充电方式",
    ],
    "配件": [],   # 兜底品类，LLM 自行判断关键参数
}

# ──────────────────────────────────────────────────────────────
# 品类自动识别：基于关键词匹配 API 数据中的产品名称/描述
# ──────────────────────────────────────────────────────────────

# 各品类对应的关键词（按优先级排序，靠前优先匹配）
_CATEGORY_KEYWORDS: list[tuple[str, list[str]]] = [
    # ── 配件子品类（必须在主品类之前，防止被手机/手表等关键词误匹配）──
    ("手写笔",   ["手写笔", "触控笔", "电容笔", "M-Pen", "stylus"]),
    ("鼠标",     ["鼠标", "Mouse", "mouse"]),
    ("表带",     ["表带", "腕带", "表链"]),
    ("电源线",   ["数据线", "充电线", "电源线", "USB线", "Type-C线",
                  "Lightning线", "编织线"]),
    ("手机壳",   ["手机壳", "保护壳", "手机套", "保护套", "手机皮套"]),
    # ── 主品类 ──
    ("智能门锁", ["门锁", "智能锁", "指纹锁", "密码锁"]),
    ("智慧屏",   ["智慧屏", "智能电视", "OLED电视", "液晶电视", "投影"]),
    ("路由器",   ["路由器", "WiFi", "Wi-Fi", "组网", "Mesh", "mesh"]),
    ("电脑",     ["MateBook", "电脑", "笔记本", "台式", "一体机", "PC", "laptop"]),  # MateBook 在 Mate 前
    ("平板",     ["MatePad", "平板", "Pad", "pad", "tablet"]),   # MatePad 在 Mate 前
    ("手机",     ["手机", "Phone", "phone", "移动电话",
                  "nova", "Mate", "P60", "P50", "Pura", "Pocket", "Flip"]),
    ("手表",     ["手表", "watch", "Watch", "GT ", "GT3", "GT4", "GT5",
                  "穿戴", "运动手表", "儿童手表"]),
    ("耳机",     ["耳机", "FreeBuds", "Buds", "TWS", "ANC",
                  "降噪", "入耳", "头戴", "耳塞"]),
    ("音响",     ["音响", "音箱", "Sound", "Speaker", "扬声器",
                  "便携音响", "蓝牙音箱"]),
    ("存储",     ["硬盘", "SSD", "U盘", "闪存", "内存卡",
                  "存储卡", "移动硬盘", "NAS"]),
    ("配件",     []),   # 兜底，无需关键词
]


def detect_category(api_data: dict, product_name: str = "") -> str:
    """识别品类。优先使用页面提取的 product_name，再 fallback 到 API 数据。"""

    def _match(text: str) -> str | None:
        """对给定文本逐一匹配品类关键词，命中则返回该品类名。"""
        for category, keywords in _CATEGORY_KEYWORDS:
            if not keywords:
                continue      # 跳过兜底
            for kw in keywords:
                if kw in text:
                    return category
        return None

    # ── 第1优先级：页面标题/DOM 提取的商品名称 ──
    if product_name:
        result = _match(product_name)
        if result:
            return result

    # ── 第2优先级：API 数据中的字段 ──
    texts: list[str] = []

    _SKIP_KEYS = frozenset({
        "giftList", "sbomGiftList", "giftInfoList", "accessories",
        "relatedProducts", "recommendProducts", "saleServiceList",
        "productBundleList", "skuSaleAttrList",
    })

    def _collect(obj, depth: int = 0):
        if depth > 4:
            return
        if isinstance(obj, dict):
            for key in ("sbomName", "sbomAbbr", "briefName", "name",
                        "skuName", "sellingPoint", "disPrdName"):
                if key in obj and isinstance(obj[key], str):
                    texts.append(obj[key])
            for k, v in obj.items():
                if k not in _SKIP_KEYS:
                    _collect(v, depth + 1)
        elif isinstance(obj, list):
            for item in obj[:5]:
                _collect(item, depth + 1)

    _collect(api_data)
    combined = " ".join(texts)
    result = _match(combined)
    return result if result else "配件"


# 广告合规禁用/慎用词类别（给 LLM 的参考提示）
AD_COMPLIANCE_GUIDANCE = """
**广告宣传合规性判断参考（依据中国《广告法》及平台规范）：**

A. 绝对化用语（禁止）：
   - "最""第一""唯一""No.1""顶级""极致""最强""最先进"等最高级表述，若无权威机构认定则属违规。
   - 示例违规：「全球最强手机」「行业第一摄像头」

B. 虚假/夸大宣传（禁止）：
   - 参数描述明显与实测常识/行业标准不符的夸张表述。
   - 示例违规：「充一次电可用一年」

C. 竞品贬低（禁止）：
   - 直接或隐晦地贬低竞争对手产品。

D. 无依据排名/认证（禁止）：
   - 声称获得某奖项、认证但无出处，或出处不可信。

E. 促销价格合规：
   - "限时""秒杀""史低价"等促销标注，需要有合理的时间或条件限定，不得无限期使用。
   - 价格优惠幅度描述需与实际面价一致。

F. 隐私/安全夸大（慎用）：
   - "100%安全""绝对保护隐私"等无法量化的安全承诺需谨慎核查。

请依据以上 A-F 类别，逐一检查 API 数据和 OCR 文字中出现的宣传性文字。
"""


class LLMValidator:
    def __init__(self, api_key=None, base_url=None, model="glm-4.7"):
        api_key = api_key or os.environ.get("OPENAI_API_KEY", "dummy")
        # 强制使用指定的代理端点，防止本地可能配置的 OPENAI_BASE_URL 把请求指回了 openai 导致 key 鉴权失败
        base_url = base_url or "https://api.z.ai/api/coding/paas/v4"
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    @staticmethod
    def _build_category_params_section(category: str) -> str:
        """根据品类返回关键参数提示文本，兜底为 '其他'。"""
        params = CATEGORY_KEY_PARAMS.get(category, CATEGORY_KEY_PARAMS["配件"])
        if not params:
            return (
                f"当前品类为【{category}】，暂无预置关键参数清单。"
                "请你根据该品类的行业惯例，自行判断哪些参数属于关键参数，并检查其完整性。"
            )
        params_str = "\n".join(f"   - {p}" for p in params)
        return (
            f"当前品类为【{category}】，该品类的关键参数清单如下（必须在 API 数据或 OCR 文字中至少有一处出现）：\n"
            f"{params_str}\n"
            "若上述任何关键参数在商详页中完全缺失，应记录为'关键参数缺失'类型的错误。"
        )

    def validate(self, product_json, ocr_items, category: str = "其他"):
        """
        ocr_items: list of {"url": str, "text": str}
        category: 商品品类，用于选择关键参数清单，默认 "其他"
        """
        # 将结构化 OCR 数据转为带图片链接的文本块
        ocr_section = ""
        for item in ocr_items:
            ocr_section += f"\n--- 图片来源：{item['url']} ---\n{item['text']}\n"

        category_params_section = self._build_category_params_section(category)

        prompt = f"""
你是一名专业的电商商品详情页质量巡检专家，同时具备广告合规审核能力。
你的任务是仔细分析从商品详情页提取的 API 结构化数据和图片 OCR 文字，对照预期标准及本提示中的规范进行全面质量检查。

## ⚠️ 关于品类标签的重要说明（必须遵守）：
系统已通过关键词自动识别出当前商品的品类为【{category}】。
**品类标签的唯一作用**是为「维度8：品类关键参数完整性检查」提供参考清单——仅此而已。
以下两种情况**绝对不得上报为错误**：
- 若你认为系统识别的品类有误（如手机被识别为电源线），请**忽略该差异**，不要以任何形式将其记录为问题或合理性存疑；
- 不得对「商品内容与品类是否匹配」作出评价或上报错误。
若品类识别明显有误，你在进行维度8检查时可依据你对商品实际内容的判断，自行合理推断并跳过，但**不得产生任何与品类判断有关的错误条目**。

---

## ⚠️ OCR 识别误差说明（重要，必须遵守）：
图片 OCR 识别并非100%准确，可能存在以下类型的**识别噪声**，这些是 OCR 引擎的技术局限，不属于商品本身的内容错误，**不得上报为问题**：
- 字母与数字形近混淆（如 'S' 被识别为 '5'、'O' 被识别为 '0'、'l' 被识别为 '1'）
- 汉字笔画相近导致的替换（如 '元' 被识别为 '品'、'名' 被识别为 '各'）
- OCR 引擎在图片边缘或背景复杂处插入多余字符（如尾部多出 '工'、'丨' 等）
- 竖排、斜体、艺术字造成的个别字符误读

**判断原则**：若某个疑似错误仅出现在 OCR 文字中、而 API 结构化数据中同一信息是正确的，则优先以 API 数据为准，视为 OCR 噪声，不上报。
只有当错误同时出现在 API 数据与 OCR 文字中，或 OCR 文字中的错误明显违反语义逻辑且无法用识别偏差解释时，才考虑上报。

---

## 重点检查维度（必须覆盖以下每一项，不得遗漏）：

1. **错别字检查**：检查 API 数据和 OCR 图片文字中是否存在错别字、错误用词、简繁体混用等文字错误。判断时请排除上述 OCR 识别噪声的干扰。

2. **专业术语检查**：检查产品参数、技术规格描述中的专业术语是否准确，是否与行业标准一致（如处理器型号、屏幕规格、接口类型等）。**以 API 结构化数据为主要判断依据**，OCR 结果仅作辅助参考。

3. **参数一致性检查**：对比 API 数据和图片 OCR 内容，检查同一参数在不同位置是否一致。**若差异可合理解释为 OCR 识别偏差，则不视为不一致。**

4. **单位一致性检查**：检查数值单位是否一致、正确（如 GB/TB 存储空间、mAh 电池容量、W 功率、Hz 刷新率等），是否存在单位混用或错用。

5. **价格核对**：
   - **价格来源**：以 API 结构化数据中的价格字段（如 `price`、`promoPrice`、`skuPrice` 等）为准，这是商品实际售价的权威来源。
   - **OCR 一致性**：检查 OCR 图片文字中出现的价格数字是否与 API 中同配置的价格一致，若不一致（且差异不可能是 OCR 噪声造成）则上报。

6. **关键信息完整性**：检查 API 数据或 OCR 中是否缺少该品类应具备的基本信息（如型号、颜色、容量等）。

7. **广告宣传合规性检查**：
{AD_COMPLIANCE_GUIDANCE}

8. **品类关键参数完整性检查**：
⚠️ **仅检查 API 结构化数据中的产品参数列表**，不检查 OCR 图片文字，因为图片文字的识别不稳定，无法准确判断参数是否完整。
{category_params_section}

9. **内容合理性判断与优化建议**：
基于你的行业知识，对商品整体内容进行合理性评估。包括两个层面：

   **a. 内容合理性检查（可能影响 passed 的问题）**：
   检查以下情形，如存在则记入 errors，type 为 "合理性存疑"：
   - 规格参数与市场同类型产品差异过大且无合理解释（如旗舰手机宣称续航100天、普通价位手机称电池30000mAh等明显失实）
   - 卖点文案与实际参数相互矛盾（如宣称"轻薄旗舰"但 API 参数中机身厚度/重量远超行业同档产品均值）
   - 价格相对配置存在明显异常（如同类配置市场价普遍2000元，该商品标价8000元且无明显差异化说明）
   - 促销描述逻辑不清：优惠力度、叠加规则或使用条件模糊且自相矛盾
   ⛔ **不在此列的情形**：商品内容与品类标签不符（例如手机页面被贴上"电源线"品类标签）——这属于系统自动识别偏差，不是商品内容问题，**不得上报**。

   **b. 优化建议（不影响 passed，存入 suggestions）**：
   基于行业最佳实践，指出可改进的内容（不当做问题上报）：
   - 卖点文案表达较平淡，可更突出差异化卖点
   - 关键参数存在但未在主图/卖点区强调
   - 促销信息可以更具吸引力或更一目了然
   - 商品详情页结构上缺少某些行业常见模块（如竞品对比表、场景图、用户评测数据等）

---

## 从 API 接口提取的结构化数据（JSON 片段）：
{json.dumps({k: v for k, v in product_json.items() if k != "specs"}, ensure_ascii=False, indent=2)[:6000]}

## 从商品详情页「参数」TAB 提取的规格参数表：
{json.dumps(product_json.get("specs", {}), ensure_ascii=False, indent=2) if product_json.get("specs") else "（未获取到参数数据）"}

## 从商品详情图片中 OCR 识别的文字（按图片来源分组）：
{ocr_section[:6000]}

---

## 输出要求：
请仔细逐步分析每个维度（1-9），然后仅输出一个合法的 JSON 对象，不要包含其他内容。
对于每个发现的问题，必须提供：问题类型、问题描述、**原文内容**（出自哪里的原始文字）；
如果问题来自图片 OCR，还必须提供该图片的 URL 链接。

允许的 type 枚举值：
  错别字 / 术语错误 / 参数不一致 / 单位错误 / 信息缺失 / 广告违规 / 关键参数缺失 / 合理性存疑

输出 JSON 结构如下（所有文字使用中文）：
{{
    "passed": true或false,
    "category": "{category}",
    "errors": [
        {{
            "type": "错别字 / 术语错误 / 参数不一致 / 单位错误 / 信息缺失 / 广告违规 / 关键参数缺失 / 合理性存疑",
            "description": "对问题的具体说明",
            "original_text": "原文中的具体文字内容",
            "source": "API数据 或 图片OCR",
            "image_url": "如果来自图片OCR则填入图片URL，否则填null",
            "ad_rule": "【仅当type为广告违规时填写】对应上文 A/B/C/D/E/F 哪条规则"
        }}
    ],
    "suggestions": [
        {{
            "aspect": "建议涉及的方面（如卖点文案、促销信息、商详结构等）",
            "suggestion": "具体的优化建议内容"
        }}
    ],
    "reason": "对整体巡检结果的综合总结说明"
}}
"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.1
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            return {
                "passed": False,
                "category": category,
                "errors": [{"type": "系统错误", "description": f"LLM API 调用失败: {str(e)}", "original_text": "", "source": "", "image_url": None, "ad_rule": None}],
                "reason": "LLM API 调用失败，无法完成校验。"
            }


if __name__ == "__main__":
    validator = LLMValidator()
    print("校验器初始化完成。")
