# 商详页自动化智能巡检工具

本项目是一个用于自动化校验电商商品详情页数据一致性、参数完整性以及宣传文案合规性的智能检测工具。

## 核心架构
该工具采用 **无头浏览器抓取 + 智能大模型推理** 的技术方案：
1. **数据与图片采集 (Browser Fetcher)**：通过 Playwright 驱动真实浏览器渲染页面，直接从 DOM 中提取页面显示的其实商品名称、价格、规格参数表、促销信息，并自动滚动收集详情页面的长图。
2. **文本提取 (PaddleOCR)**：自动下载详情长图，通过内置的 `PaddleOCR` 引擎对图片进行本地图像文字识别，提取所有的商品宣发图文信息。
3. **AI 逻辑验证引擎 (LLM Validator)**：将提取到的所有页面结构化数据和 OCR 文本组合作为上下文，交给 LLM（大语言模型，默认配置为 `glm-4.7`）进行智能理解与柔性推理验证。引擎会自动探测商品品类，并对品类关键参数完整性、价格一致性、错别字/术语、广告法合规等维度进行全面检查。
4. **可视化报告 (Report Generator)**：一键生成美观的 HTML 可视化巡检报告，包含评估摘要、错误详情卡片（附问题图片缩略图）和优化建议。

## 环境依赖
* Python 3.9+ (推荐使用 Python 3.11)
* [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 与 PaddlePaddle 框架
* Playwright (用于页面渲染和 DOM 数据提取)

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
# 如果使用了智谱等兼容 OpenAI 格式的其他厂商 API，如：
export OPENAI_BASE_URL="https://open.bigmodel.cn/api/paas/v4/"
```

### 2. 执行检测 CLI
使用 `main.py` 传入目标商品的 URL 即可开始自动化巡检。**注意：工具会自动识别当前商品品类及应具备的基准参数，无需手动提供测试基准文件。**

```bash
python src/main.py --url "https://www.example.com/product/12345.html"
```

**命令行参数：**
* `--url`: (必填) 需要检测的商品详情页完整 URL 链接。
* `--output`: (选填) 分析报告输出文件前缀，默认为 `report`。工具会自动生成 `report.json` 和 `report.html`。
* `--max-images`: (选填) 允许 OCR 处理的最大详情图数量，默认为 `40` 张。

### 3. 结果查看
脚本会在终端输出运行进度及 LLM 的推理结果，例如：
```text
==================================================
VERIFICATION RESULT
==================================================
Passed: ❌ NO
[错别字] - 电池容量标识错误 (原文: "50000mAh大电池")
[参数不一致] - 价格信息不符 (原文: "首发优惠价 2999" -> 实际页面价格为 3599)
[广告违规] - 绝对化用语 (原文: "全球最强处理器")
==================================================
✅ 详细数据已保存至: report.json
✅ 可视化报告已生成: report.html
```
详细的 Json 报告及美观的 HTML 网页报告会默认保存在工作目录中，使用浏览器打开 `report.html` 即可直观查看带图文的详细问题清单与优化建议。
