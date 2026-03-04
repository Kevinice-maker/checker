import argparse
import json
import sys
from fetcher import VmallHybridFetcher
from ocr_processor import VmallOCRProcessor
from validator import LLMValidator, detect_category
from report_generator import generate_html_report

def main():
    parser = argparse.ArgumentParser(description="Vmall 商详页巡检工具")
    parser.add_argument("--url", required=True, help="Vmall 商品详情页 URL")
    parser.add_argument("--output", default="report.json", help="输出报告 JSON 文件路径")
    parser.add_argument(
        "--max-images",
        type=int,
        default=40,
        help="OCR 识别的最大图片数量，默认 40"
    )
    
    args = parser.parse_args()
    
    print(f"[*] 开始巡检：{args.url}")
    
    # 1. 抓取数据
    print("\n[1/3] 正在抓取 API 数据与商品图片...")
    fetcher = VmallHybridFetcher(headless=True)
    try:
         fetch_result = fetcher.fetch(args.url)
    finally:
         fetcher.close()
    
    api_data = fetch_result.get("api_data", {})
    images = fetch_result.get("images", [])
    product_name = fetch_result.get("product_name", "")

    # 自动识别品类（优先使用页面提取的产品名称）
    category = detect_category(api_data, product_name=product_name)

    print(f"      商品名称：{product_name}")
    print(f"      已获取 API 数据模块：{list(api_data.keys())}")
    print(f"      自动识别品类：【{category}】")
    print(f"      共发现 {len(images)} 张商品详情图")

    # 2. OCR 文字识别（结构化输出，保留图片 URL）
    print("\n[2/3] 正在使用 PaddleOCR 提取图片文字...")
    ocr_items = []  # 每项格式：{"url": str, "text": str}
    ocr_processor = VmallOCRProcessor()
    
    # 最多处理 max_images 张图
    target_images = images[:args.max_images]
    for idx, img_url in enumerate(target_images):
        print(f"      OCR 识别 [{idx+1}/{len(target_images)}]：{img_url}")
        text = ocr_processor.extract_text_from_url(img_url)
        if text:
            ocr_items.append({"url": img_url, "text": text})
            
    ocr_processor.cleanup()
    total_chars = sum(len(item["text"]) for item in ocr_items)
    print(f"      OCR 共提取到 {total_chars} 个字符，涵盖 {len(ocr_items)} 张图片")

    # 3. LLM 大模型校验
    print("\n[3/3] 正在调用大模型进行智能校验...")
    validator = LLMValidator()
    
    result = validator.validate(
        product_json=api_data,
        ocr_items=ocr_items,
        category=category
    )
    
    # 输出报告
    print("\n" + "="*60)
    print("巡检报告")
    print("="*60)
    print(f"校验结果：{'✅ 通过' if result.get('passed') else '❌ 不通过'}")
    
    errors = result.get("errors", [])
    if errors:
        print(f"\n发现 {len(errors)} 个问题：")
        for i, err in enumerate(errors, 1):
            if isinstance(err, dict):
                print(f"\n  [{i}] 【{err.get('type', '问题')}】{err.get('description', '')}")
                if err.get("original_text"):
                    print(f"       原文内容：「{err.get('original_text')}」")
                if err.get("source"):
                    print(f"       来源：{err.get('source')}")
                if err.get("image_url"):
                    print(f"       图片链接：{err.get('image_url')}")
                if err.get("ad_rule"):
                    print(f"       广告违规条款：{err.get('ad_rule')}")
            else:
                # 兼容旧格式字符串
                print(f"  [{i}] {err}")
    
    print(f"\n推理说明：\n{result.get('reason')}")

    suggestions = result.get("suggestions", [])
    if suggestions:
        print(f"\n💡 优化建议（共 {len(suggestions)} 条）：")
        for i, s in enumerate(suggestions, 1):
            if isinstance(s, dict):
                print(f"\n  [{i}] 【{s.get('aspect', '建议')}】")
                print(f"       {s.get('suggestion', '')}")
            else:
                print(f"  [{i}] {s}")
    print("="*60)
    
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 报告已保存至 {args.output}")

    # 生成 HTML 报告
    html_path = str(args.output).rsplit(".", 1)[0] + ".html"
    generate_html_report(result, url=args.url, output_path=html_path)
    print(f"HTML 报告已保存至 {html_path}")

if __name__ == "__main__":
    main()
