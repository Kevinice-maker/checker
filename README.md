# Vmall 商详页自动化巡检工具

本项目是一个用于自动化校验华为商城 (Vmall) 商品详情页商品信息、价格、参数、以及宣传文案正确性的检测工具。

## 核心架构
该工具采用 **混合双擎抓取 + 智能大模型推理** 的技术方案：
1. **数据与长图采集 (Hybrid Fetcher)**：通过拦截 API 请求极速获取商详页的底层 JSON 数据源（价格、SKU名称、详细参数），并提取商详底部的长图列表。
2. **文本提取 (PaddleOCR)**：自动下载详情长图，通过内置的 `PaddleOCR` 引擎对图片进行本地图像文字识别，提取所有的商品宣发图文信息。
3. **AI 逻辑验证引擎 (LLM Validator)**：舍弃了脆弱的正则匹配规则，将提取到的所有 API JSON 数据和 OCR 文本组合作为上下文，交给 LLM（大语言模型，默认配置为 `glm-4.7`）进行智能理解与柔性推理验证。

## 环境依赖
* Python 3.9+ (推荐使用 Python 3.11)
* [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 与 PaddlePaddle 框架
* Playwright (用于静默加载页面抓取请求)

### 安装步骤
1. 克隆/进入项目目录。
2. 激活虚拟环境并安装 Python 依赖：
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## 使用说明

### 1. 配置环境变量
由于验证引擎依赖于通过 OpenAI 兼容接口调用的 LLM，你需要提供你的 API 秘钥（以及如果使用的是其他平台模型，可以指定 Base URL）：

```bash
# MacOS/Linux
export OPENAI_API_KEY="你的秘钥"
# 如果使用了智谱等兼容 OpenAI 格式的其他厂商 API
export OPENAI_BASE_URL="https://api.z.ai/api/coding/paas/v4"
```

### 2. 准备预期标准文件 (Expected JSON)
你需要给出一个预期标准字典（JSON格式），描述你希望检测的该款手机**应该长什么样、卖多少钱、包含什么宣发亮点**。例如创建 `test_expected.json`：
```json
{
  "product_name": "nova 15 Ultra",
  "expected_price": "4699",
  "memory": "256GB",
  "color": "带感绿",
  "promotions": ["下拉至商详页教育认证额外优惠100元"]
}
```

### 3. 执行检测 CLI
使用 `main.py` 传入目标商品的 URL 以及预期文件：
```bash
python src/main.py --url "https://www.vmall.com/product/comdetail/index.html?prdId=10086970282543&sbomCode=2601010599903" --expected test_expected.json
```

**命令行参数：**
* `--url`: (必填) 需要检测的 Vmall 商品详情页完整 URL 链接。
* `--expected`: (必填) 预期校验标准文件路径（如上方的 `test_expected.json`）。
* `--output`: (选填) 分析报告输出文件名，默认为 `report.json`。

### 4. 结果查看
脚本会在终端输出 LLM 的推理结果，例如：
```text
==================================================
VERIFICATION RESULT
==================================================
Passed: ✅ YES / ❌ NO
Errors:
  - 发现实际原价是 4999，但不符合预期文件中设定的 4699。
Reason:
价格信息提取不一致，宣发长图中成功找到了关于 100W 充电的文案但缺失了屏幕刷新率信息。
==================================================
Saved detailed report to report.json
```
详细的 Json 报告会默认保存在工作目录的 `report.json` 中。
