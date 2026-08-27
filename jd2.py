"""
京东搜索商品爬虫（增强版）
功能：支持多页翻页、断点续爬、随机延迟、异常重试，适合采集数万条数据。
"""

import csv
import random
import time
import json
from playwright.sync_api import sync_playwright

# ---------- 辅助函数 ----------

def save_progress(page_num, total_count):
    """
    保存当前爬取进度到本地 JSON 文件，用于断点续爬。
    :param page_num: 当前已完成的页码（例如爬完第5页，则记录5）
    :param total_count: 目前已累计采集的商品数量
    """
    with open("progress.json", "w", encoding="utf-8") as f:
        json.dump({"page": page_num, "count": total_count}, f)

def load_progress():
    """
    加载之前的爬取进度，若不存在则返回初始状态。
    :return: dict {'page': 页码, 'count': 累计数量}
    """
    try:
        with open("progress.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"page": 0, "count": 0}

# ---------- 主爬虫函数 ----------

def scrape_jd(keyword, target_count=50000):
    """
    京东商品搜索爬虫主函数。
    :param keyword: 搜索关键词
    :param target_count: 目标采集条数，达到后自动停止
    """
    # 1. 加载进度，确定起始页码
    progress = load_progress()
    start_page = progress["page"] + 1          # 从下一页开始
    total_collected = progress["count"]        # 已采集数量

    # 2. 启动 Playwright（使用同步 API）
    with sync_playwright() as p:
        # 启动 Chromium 浏览器（headless=False 便于观察，也可以改为 True 提高性能）
        browser = p.chromium.launch(
            headless=False,
            args=['--disable-blink-features=AutomationControlled']  # 去除自动化特征
        )
        # 创建浏览器上下文，设置 User-Agent 和视口大小
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={'width': 1920, 'height': 1080}
        )
        page = context.new_page()

        # 可选：如果之前保存了登录 Cookies，可加载以降低风控（此处略）

        # 3. 翻页循环
        page_num = start_page
        while total_collected < target_count:
            # 构造京东搜索页 URL（page 参数控制页码）
            url = f"https://search.jd.com/Search?keyword={keyword}&page={page_num}&s={1 + (page_num-1)*60}&click=0"
            print(f"🌐 正在爬取第 {page_num} 页，当前已收集 {total_collected} 条")

            try:
                # ----- 3.1 访问页面并等待商品容器加载 -----
                page.goto(url, timeout=30000, wait_until='domcontentloaded')
                # 等待至少一个商品元素出现（data-sku 是每个商品的唯一标识）
                page.wait_for_selector('div[data-sku]', timeout=15000)

                # ----- 3.2 模拟人类滚动行为（分多次小幅滚动） -----
                for _ in range(3):
                    page.evaluate(f"window.scrollTo(0, {random.randint(300, 800)})")
                    time.sleep(random.uniform(1, 2.5))   # 随机停顿

                # ----- 滚动到底部，加载所有商品 -----
                print("🔄 正在滚动加载更多商品...")
                last_height = page.evaluate("document.body.scrollHeight")
                scroll_attempts = 0
                while scroll_attempts < 5:  # 最多尝试5次，防止死循环
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(random.uniform(2, 4))
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        break
                    last_height = new_height
                    scroll_attempts += 1
                print("✅ 滚动完成，准备提取商品")

                # 等待价格元素加载（部分页面价格异步加载，这里给一个额外等待）
                try:
                    page.wait_for_selector('._yen_65r2s_18', timeout=5000)
                except:
                    pass  # 若价格未加载也不强求，后续提取时容错

                # ----- 3.3 提取本页所有商品信息 -----
                items = page.query_selector_all('div[data-sku]')
                print(f"📦 本页找到 {len(items)} 个商品")

                page_data = []   # 暂存本页数据

                for item in items:
                    try:
                        # 1. 提取标题（使用 locator，带自动等待和 first 防报错）
                        # 注：如果是新版京东动态类名，优先用模糊匹配；如果不是，会回退到 .p-name a em
                        title_locator = item.locator('div[class*="_goods_title_container"] span').first
                        if title_locator.count() > 0:
                            title = title_locator.inner_text().strip()
                        else:
                            # 万一上面的新版没找到，试试老版写法（备选方案）
                            fallback_title = item.locator('.p-name a em').first
                            title = fallback_title.inner_text().strip() if fallback_title.count() > 0 else ""

                        # 2. 提取价格（新版京东价格通常在最外层是 strong 或 span 里的 i）
                        # 建议：用 F12 看一下真实网页，用 div[class*="price"] 这种模糊前缀代替 .p-price
                        price_locator = item.locator('div[class*="_yen_65r2s_18"] span').first
                        price = price_locator.inner_text().strip() if price_locator.count() > 0 else "N/A"

                        # 3. 提取店铺名称
                        shop_locator = item.locator('div[class*="_name_3z0zc_15"] span').first
                        shop = shop_locator.inner_text().strip() if shop_locator.count() > 0 else "N/A"

                        # 4. 提取商品链接（直接用 data-sku 拼接，这是最稳的，因为页面没有直接的 item.jd.com 链接）
                        sku = item.get_attribute("data-sku")
                        if sku:
                            link = f"https://item.jd.com/{sku}.html"
                        else:
                            link = ""

                        page_data.append({
                            "title": title,
                            "price": price,
                            "shop": shop,
                            "link": link
                        })

                    except Exception as e:
                        print(f"⚠️ 提取单个商品失败: {e}")
                        continue

                # ----- 3.4 写入 CSV（每页立即追加，避免内存堆积） -----
                with open(f"jd_{keyword}.csv", "a", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=["sku", "title", "price", "shop", "link"])
                    # 如果是第一页（且是第一次写入），写入表头
                    if page_num == 1 and progress["page"] == 0:
                        writer.writeheader()
                    writer.writerows(page_data)

                # 更新进度
                total_collected += len(page_data)
                save_progress(page_num, total_collected)

                # ----- 3.5 翻页前随机延迟，降低风险 -----
                time.sleep(random.uniform(3, 8))

                # ----- 3.6 检查是否还有下一页 -----
                # 京东的“下一页”按钮 class 含 'pn-next'，若禁用则不可点击
                next_btn = page.query_selector('.pn-next')
                if not next_btn or 'disabled' in (next_btn.get_attribute('class') or ''):
                    print("✅ 已到达最后一页")
                    break

                page_num += 1   # 下一页

            except Exception as e:
                print(f"❌ 第 {page_num} 页爬取失败: {e}")
                # 重试：等待10秒后重试当前页（不翻页）
                time.sleep(10)
                continue   # 跳过本次循环的后续语句，重新执行 while 循环

        # 4. 关闭浏览器
        browser.close()
        print(f"🎉 爬取完成，共收集 {total_collected} 条数据")

# ---------- 程序入口 ----------
if __name__ == "__main__":
    # 调用爬虫，关键词“手机”，目标采集 50000 条（可根据需要修改）
    scrape_jd("手机", target_count=50000)