import os
import requests
from logging import getLogger

# ── macOS 兼容性补丁 ──────────────────────────────────────────────
# macOS 会在目录中生成 "._" 前缀的资源分叉文件（二进制），
# matplotlib 的 stylelib 加载器会把它们当作 .mplstyle 读取，
# 因为它们是二进制内容，所以会抛出 UTF-8 解码错误并导致 PaddleOCR 初始化失败。
# 此补丁在 matplotlib 被导入之前，将其 rc_params_from_file 函数包一层 try/except，
# 以便静默跳过所有无法解码的文件，而不是崩溃。
try:
    import matplotlib as _mpl
    import matplotlib.style.core as _mpl_style_core
    _orig_rc_params_from_file = _mpl_style_core.rc_params_from_file

    def _safe_rc_params_from_file(fname, *args, **kwargs):
        try:
            return _orig_rc_params_from_file(fname, *args, **kwargs)
        except (UnicodeDecodeError, Exception):
            return _mpl.RcParams()

    _mpl_style_core.rc_params_from_file = _safe_rc_params_from_file
except Exception:
    pass  # matplotlib 未安装时忽略
# ─────────────────────────────────────────────────────────────────


class VmallOCRProcessor:
    def __init__(self, lang="ch", confidence_threshold=0.7):
        """
        confidence_threshold: 只保留置信度高于此值的识别结果，减少误报
        """
        print("正在初始化 PaddleOCR (v3)...")
        # 跳过 PaddlePaddle X 的联网模型源检查（加速启动）
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        getLogger("ppocr").setLevel(40)   # 屏蔽冗余日志
        getLogger("ppdet").setLevel(40)
        
        self.confidence_threshold = confidence_threshold
        self.temp_dir = "temp_images"
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)
        
        # PaddleOCR v3 接口：不支持 use_angle_cls / show_log
        try:
            from paddleocr import PaddleOCR
            self.ocr = PaddleOCR(lang=lang)
            self._api_version = 3
        except Exception as e:
            print(f"PaddleOCR 初始化失败: {e}")
            self.ocr = None
            self._api_version = None

    def _parse_result(self, ocr_result):
        """解析 PaddleOCR v3 的 OCRResult 对象。
        v3 返回: list[OCRResult]，每个 OCRResult 有 rec_texts 和 rec_scores 两个列表属性。
        """
        text_lines = []
        if not ocr_result:
            return text_lines

        for page in ocr_result:
            try:
                # v3: OCRResult 有 rec_texts / rec_scores 批量属性
                rec_texts  = page.get("rec_texts")  if hasattr(page, "get") else getattr(page, "rec_texts",  None)
                rec_scores = page.get("rec_scores") if hasattr(page, "get") else getattr(page, "rec_scores", None)

                if rec_texts is not None and rec_scores is not None:
                    for text, score in zip(rec_texts, rec_scores):
                        if text and float(score) >= self.confidence_threshold:
                            text_lines.append(text)
                    continue  # 已处理，跳过下方兜底

                # v2 兜底格式: list of [bbox, (text, score)]
                items = page if isinstance(page, list) else []
                for line in items:
                    if isinstance(line, (list, tuple)) and len(line) == 2:
                        text_info = line[1]
                        if isinstance(text_info, (list, tuple)) and len(text_info) == 2:
                            text, score = text_info
                            if score >= self.confidence_threshold:
                                text_lines.append(text)
            except Exception:
                continue

        return text_lines

    def extract_text_from_url(self, url):
        """下载图片并提取文字，仅保留高置信度结果。"""
        if self.ocr is None:
            return ""
        try:
            filename = url.split("/")[-1].split("?")[0]
            if not filename.lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
                filename += '.jpg'
            
            filepath = os.path.join(self.temp_dir, filename)
            
            # 下载（如果本地不存在）
            if not os.path.exists(filepath):
                print(f"下载图片 {url}...")
                resp = requests.get(url, timeout=15)
                resp.raise_for_status()
                with open(filepath, 'wb') as f:
                    f.write(resp.content)
            
            print(f"OCR 识别中：{filename}...")
            result = self.ocr.ocr(filepath)
            text_lines = self._parse_result(result)
            return "\n".join(text_lines)
            
        except Exception as e:
            print(f"处理图片时出错 {url}: {e}")
            return ""

    def cleanup(self):
        """清理临时图片目录。"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

if __name__ == "__main__":
    import json
    with open("product_info.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    images = data.get("images", [])
    if images:
        processor = VmallOCRProcessor(confidence_threshold=0.7)
        for img in images[:2]:
            text = processor.extract_text_from_url(img)
            print("-" * 40)
            print(f"来源：{img}")
            print(text)
        processor.cleanup()
