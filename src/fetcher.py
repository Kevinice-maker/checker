import json
import time
import re
from playwright.sync_api import sync_playwright


class VmallHybridFetcher:
    def __init__(self, headless=True):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=headless)
        self.context = self.browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36"
        )
        self.page = self.context.new_page()

    # ──────────────────────────────────────────────────────────
    #  主入口
    # ──────────────────────────────────────────────────────────
    def fetch(self, url):
        """完整抓取商品详情页数据，全部通过浏览器 DOM 提取。"""

        print(f"Navigating to {url}")
        self.page.goto(url)
        self.page.wait_for_load_state("networkidle", timeout=15000)
        time.sleep(2)

        # ── 1. 商品基础信息（名称、价格、卖点、配色、版本等）──
        print("正在提取商品基础信息...")
        product_info = self._extract_product_info()

        # ── 2. 滚动加载详情图 ──
        print("Scrolling page to trigger lazy loading...")
        images = self._extract_images()

        # ── 3. 参数 TAB 页 ──
        print("正在提取参数 TAB 页数据...")
        specs = self._extract_specs()

        # ── 4. 促销信息 ──
        print("正在提取促销信息...")
        promos = self._extract_promos()

        # 组装输出
        page_data = {
            "productInfo": product_info,
            "specs": specs,
            "promos": promos,
        }

        product_name = product_info.get("productName", "")
        print(f"      商品名称：{product_name}")
        print(f"      价格：¥{product_info.get('price', '未知')}")
        print(f"      颜色：{product_info.get('colors', [])}")
        print(f"      版本：{product_info.get('versions', [])}")
        print(f"      从参数 TAB 页提取到 {len(specs)} 项规格参数")
        print(f"      共发现 {len(images)} 张商品详情图")

        return {
            "api_data": page_data,
            "images": images,
            "product_name": product_name,
        }

    # ──────────────────────────────────────────────────────────
    #  商品基础信息
    # ──────────────────────────────────────────────────────────
    def _extract_product_info(self):
        """从页面 DOM 提取产品名称、价格、卖点、颜色、版本等。"""
        return self.page.evaluate("""() => {
            const result = {};
            const divs = document.querySelectorAll('div[dir="auto"]');
            const all = [];
            for (const div of divs) {
                const t = div.textContent.trim();
                const s = div.getAttribute('style') || '';
                const m = s.match(/font-size:\\s*(\\d+)px/);
                if (t) all.push({ text: t, fs: m ? parseInt(m[1]) : 0 });
            }

            // 商品名称：第一个 ≥22px 且长度>3 的文本
            for (const item of all) {
                if (item.fs >= 22 && item.text.length > 3 && item.text.length < 150) {
                    result.productName = item.text;
                    break;
                }
            }

            // 价格：第一个 30px 纯数字
            for (const item of all) {
                if (item.fs === 30 && /^\\d+(\\.\\d+)?$/.test(item.text)) {
                    result.price = item.text;
                    break;
                }
            }

            // 卖点描述：紧跟商品名称之后、价格之前的文本
            let foundName = false;
            for (const item of all) {
                if (item.text === result.productName) { foundName = true; continue; }
                if (foundName && item.text.length > 10 && item.fs <= 16) {
                    result.sellingPoint = item.text;
                    break;
                }
                if (item.text === '¥') break;  // 到价格区域了
            }

            // 颜色 & 版本（在 20px 标题 "颜色"/"版本" 下的 16px 文本）
            result.colors = [];
            result.versions = [];
            let section = null;
            let passedPrice = false;
            for (const item of all) {
                if (item.fs === 30 && /^\\d+/.test(item.text)) passedPrice = true;
                if (!passedPrice) continue;

                if (item.fs === 20 && item.text === '颜色') { section = 'color'; continue; }
                if (item.fs === 20 && item.text === '版本') { section = 'version'; continue; }
                if (item.fs === 20 && item.text !== '¥' && section) { section = null; continue; }

                if (section === 'color' && item.fs === 16 && item.text.length < 20) {
                    result.colors.push(item.text);
                }
                if (section === 'version' && item.fs === 16 && item.text.length < 30) {
                    result.versions.push(item.text);
                }
            }

            // 已选配置
            for (const item of all) {
                if (item.text.startsWith('已选：') || item.text.startsWith('已选:')) {
                    result.selectedConfig = item.text;
                    break;
                }
            }

            // 服务标签
            result.services = [];
            const svcKeywords = ['官方正品','价格保护','7天无理由退货',
                                 '满48元包邮','退换货上门取件','华为碎屏服务'];
            for (const item of all) {
                if (svcKeywords.some(k => item.text.includes(k))) {
                    result.services.push(item.text);
                }
            }

            return result;
        }""")

    # ──────────────────────────────────────────────────────────
    #  促销信息
    # ──────────────────────────────────────────────────────────
    def _extract_promos(self):
        """提取页面上的促销/优惠条目。"""
        promos = []
        try:
            promo_items = self.page.evaluate("""() => {
                const results = [];
                const divs = document.querySelectorAll('div[dir="auto"]');
                for (const div of divs) {
                    const t = div.textContent.trim();
                    if (t.includes('优惠') || t.includes('活动') ||
                        t.includes('赠') || t.includes('补贴') ||
                        t.includes('满减') || t.includes('立省') ||
                        t.includes('折扣') || t.includes('券')) {
                        if (t.length > 3 && t.length < 200) {
                            results.push(t);
                        }
                    }
                    if (results.length >= 10) break;
                }
                return results;
            }""")
            promos = list(dict.fromkeys(promo_items))  # 去重保序
        except Exception as e:
            print(f"      促销信息提取失败：{e}")
        return promos

    # ──────────────────────────────────────────────────────────
    #  商品详情图片
    # ──────────────────────────────────────────────────────────
    def _extract_images(self):
        """滚动页面加载并收集商品详情图片 URL。"""
        for _ in range(10):
            self.page.mouse.wheel(0, 1000)
            time.sleep(0.5)

        images = []
        img_elements = self.page.query_selector_all("img")
        for img in img_elements:
            src = img.get_attribute("src")
            if not src:
                continue
            if ("/pimages/" in src or "detail" in src) and not src.endswith(".gif"):
                if src.startswith("//"):
                    src = "https:" + src
                if src not in images:
                    images.append(src)

        # 回到顶部，为后续参数 TAB 点击做准备
        self.page.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.5)
        return images

    # ──────────────────────────────────────────────────────────
    #  参数 TAB 页
    # ──────────────────────────────────────────────────────────
    def _extract_specs(self):
        """点击参数 TAB，提取规格参数表。"""
        specs = {}
        try:
            tab = self.page.locator('text=参数').first
            tab.click()
            time.sleep(2)

            for _ in range(5):
                self.page.mouse.wheel(0, 800)
                time.sleep(0.3)

            specs = self.page.evaluate('''() => {
                const result = {};
                const allDivs = document.querySelectorAll('div[dir="auto"]');
                let inParams = false;
                let currentKey = null;

                for (const div of allDivs) {
                    const text = div.textContent.trim();
                    if (!text) continue;
                    const style = div.getAttribute('style') || '';

                    if (text === '主要参数') { inParams = true; continue; }
                    if (!inParams) continue;
                    if (text.startsWith('为提供尽可能准确') ||
                        text === '包装清单' || text === '售后服务') break;

                    if (style.includes('0, 0, 0, 0.9')) {
                        currentKey = text;
                    } else if (style.includes('0, 0, 0, 0.6') && currentKey) {
                        result[currentKey] = text;
                        currentKey = null;
                    } else if (style.includes('0, 0, 0, 0.5')) {
                        currentKey = null;
                    }
                }
                return result;
            }''')
        except Exception as e:
            print(f"      参数 TAB 页提取失败：{e}")
        return specs

    # ──────────────────────────────────────────────────────────
    #  关闭
    # ──────────────────────────────────────────────────────────
    def close(self):
        self.browser.close()
        self.playwright.stop()


if __name__ == "__main__":
    fetcher = VmallHybridFetcher(headless=True)
    url = "https://www.vmall.com/product/comdetail/index.html?prdId=10086970282543&sbomCode=2601010599903"
    result = fetcher.fetch(url)

    with open("product_info.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("Saved to product_info.json")
    print("Data Keys:", result["api_data"].keys())
