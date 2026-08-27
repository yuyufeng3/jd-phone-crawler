import csv
import time
from playwright.sync_api import sync_playwright
# 1. 导入插件
from playwright_stealth import stealth_sync

def main():
    with sync_playwright() as p:
        # 启动浏览器（headless=False 可以看到浏览器操作过程，方便观察是否被拦截）
        browser = p.chromium.launch(headless=False)

        page = browser.new_page()
        #指纹
        stealth_sync(page)
        # 设置更真实的 User-Agent（其实 playwright 默认已模拟，这里再强化一下）
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        })

        # 搜索关键词
        keyword = "手机"
        url = f"https://search.jd.com/Search?keyword={keyword}"
        print(f"🌐 正在访问: {url}")
        page.goto(url)
        time.sleep(30)
        # 等待商品列表出现（京东搜索页商品容器 class 通常是 'gl-item'）
        try:
            page.wait_for_selector('div[data-sku]', timeout=15000)
            print("✅ 商品列表加载成功")
        except Exception as e:
            print("⚠️ 等待商品列表超时，可能页面结构变化或反爬")
            page.screenshot(path="jd_search_error.png")
            browser.close()
            return

        # 模拟向下滚动，触发懒加载（可选，可以让更多商品出现）
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(5)  # 等待加载

        # 获取所有商品元素
        items = page.query_selector_all('div[data-sku]')
        print(f"📦 找到 {len(items)} 个商品")

        data = []
        for item in items:
            try:
                # 商品标题
                title_elem = item.query_selector('div[class*="_goods_title_container"] span')
                title = title_elem.inner_text().strip() if title_elem else "N/A"

                # # 商品价格（有些价格可能在单独的结构里）
                # price_elem = item.query_selector(".p-price i")
                # price = price_elem.inner_text().strip() if price_elem else "N/A"
                #
                # # 商品链接
                # link_elem = item.query_selector(".p-name a")
                # link = "https:" + link_elem.get_attribute("href") if link_elem else ""
                #
                # # 店铺名称（可选）
                # shop_elem = item.query_selector(".p-shop a")
                # shop = shop_elem.inner_text().strip() if shop_elem else "N/A"

                data.append({
                    "title": title,
                    # "price": price,
                    # "shop": shop,
                    # "link": link
                })
            except Exception as e:
                print(f"⚠️ 提取单个商品失败: {e}")
                continue

        # 保存 CSV
        if data:
            with open("jd_手机.csv", "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=["title", "price", "shop", "link"])
                writer.writeheader()
                writer.writerows(data)
            print(f"✅ 数据已保存到 jd_手机.csv，共 {len(data)} 条")
        else:
            print("❌ 没有提取到任何商品，可能页面加载失败或选择器变化")

        # 截图保存页面
        page.screenshot(path="jd_search_result.png")
        print("📸 页面截图已保存为 jd_search_result.png")

        browser.close()

if __name__ == "__main__":
    main()