"""
京东搜索商品爬虫（终极防封版）
功能：支持多页点击翻页、断点续爬、随机延迟、异常重试、完整懒加载。
"""
import csv
import random
import time
import json
from playwright.sync_api import sync_playwright

# ---------- 辅助函数 ----------
def save_progress(page_num, total_count):
    with open("progress.json", "w", encoding="utf-8") as f:
        json.dump({"page": page_num, "count": total_count}, f)

def load_progress():
    try:
        with open("progress.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"page": 0, "count": 0}

# ---------- 主爬虫函数 ----------
def scrape_jd(keyword, target_count=500):
    progress = load_progress()
    start_page = progress["page"] + 1
    total_collected = progress["count"]
    page_num = start_page

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled']
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={'width': 1920, 'height': 1080}
        )
        page = context.new_page()

        print("🌐 正在进入搜索页...")
        page.goto(f"https://search.jd.com/Search?keyword={keyword}", wait_until='domcontentloaded')
        page.wait_for_selector('div[data-sku]', timeout=30000)

        # 如果有断点续爬，需要连续点击“下一页”按钮到达目标页
        if start_page > 1:
            print(f"🔄 正在自动跳转到第 {start_page} 页...")
            for _ in range(start_page - 1):
                next_btn = page.get_by_text("下一页")
                if next_btn.count() > 0:
                    next_btn.first.click()
                    for _ in range(3):
                        page.evaluate(f"window.scrollTo(0, {random.randint(300, 800)})")
                        time.sleep(random.uniform(1, 2.5))
                    page.wait_for_timeout(random.uniform(2, 4))
                    page.wait_for_selector('div[data-sku]', timeout=15000)

        # 主循环
        while total_collected < target_count:
            print(f"🌐 正在爬取第 {page_num} 页，当前已收集 {total_collected} 条")
            try:
                # ----- 1. 完整的滚动逻辑 -----
                for _ in range(3):
                    page.evaluate(f"window.scrollTo(0, {random.randint(300, 800)})")
                    time.sleep(random.uniform(1, 2.5))

                print("🔄 正在滚动加载更多商品...")
                last_height = page.evaluate("document.body.scrollHeight")
                scroll_attempts = 0
                while scroll_attempts < 5:
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(random.uniform(2, 4))
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        break
                    last_height = new_height
                    scroll_attempts += 1
                print("✅ 滚动完成，准备提取商品")

                # ----- 2. 提取本页所有商品 -----
                items = page.locator('div[data-sku]')
                count = items.count()
                print(f"📦 本页找到 {count} 个商品")

                page_data = []
                # 注意：把 print 放在循环内部，且 item 赋值之后！
                for i in range(count):
                    item = items.nth(i)
                    try:
                        # 调试用：打印当前盒子里的全部文本，看看价格到底在哪里
                        # print("当前盒子里的全部文本：", item.inner_text())

                        # 提取 SKU 和 链接
                        sku = item.get_attribute("data-sku")
                        link = f"https://item.jd.com/{sku}.html" if sku else ""

                        # 提取标题
                        title_locator = item.locator('div[class*="_goods_title_container"] span').first
                        title = title_locator.inner_text().strip() if title_locator.count() > 0 else "N/A"

                        # 提取价格（直接抓包含数字的整个盒子，再清理换行符）
                        price_locator = item.locator('span[class*="_price"] span').first
                        if price_locator.count() > 0:
                            # 抓出来是 "¥\n1486\n.\n65"，用 replace 去掉换行符拼成 "¥1486.65"
                            price = price_locator.inner_text().replace('\n', '').strip()
                        else:
                            price = "N/A"
                        # 提取店铺（终极解法：直接找包含“店”字的元素，或者“自营”）
                        shop_locator = item.locator("xpath=//*[contains(text(), '店')]").first
                        if shop_locator.count() > 0:
                            shop = shop_locator.inner_text().strip()
                        else:
                            shop_locator = item.locator("xpath=//*[contains(text(), '自营')]").first
                            shop = shop_locator.inner_text().strip() if shop_locator.count() > 0 else "N/A"

                        page_data.append({
                            "sku": sku,
                            "title": title,
                            "price": price,
                            "shop": shop,
                            "link": link
                        })
                    except Exception as e:
                        print(f"⚠️ 提取第 {i} 个商品失败: {e}")
                        continue

                # ----- 3. 写入 CSV -----
                if page_data:
                    with open(f"jd_{keyword}.csv", "a", newline="", encoding="utf-8-sig") as f:
                        writer = csv.DictWriter(f, fieldnames=["sku", "title", "price", "shop", "link"])
                        if page_num == 1 and progress["page"] == 0:
                            writer.writeheader()
                        writer.writerows(page_data)

                    total_collected += len(page_data)
                    save_progress(page_num, total_collected)

                # ----- 4. 翻页前随机延迟 -----
                time.sleep(random.uniform(3, 8))

                # ----- 5. 点击下一页 -----
                next_btn = page.get_by_text("下一页")
                if next_btn.count() == 0:
                    print("✅ 已到达最后一页，没有下一页按钮了")
                    break

                next_btn.first.click()
                page_num += 1

                page.wait_for_timeout(random.uniform(3, 5))
                # 注意：这里如果翻页后遇到验证码，wait_for_selector会超时报错，
                # 跑到下面的 except 里截图，避免死循环。
                page.wait_for_selector('div[data-sku]', timeout=15000)
                print(f"🔄 点击翻页成功，准备进入第 {page_num} 页")

            except Exception as e:
                print(f"❌ 第 {page_num} 页爬取失败: {e}")
                page.screenshot(path="jd_blocked_error.png")
                time.sleep(10)
                continue

        browser.close()
        print(f"🎉 爬取完成，共收集 {total_collected} 条数据")

if __name__ == "__main__":
    scrape_jd("手机", target_count=50000)