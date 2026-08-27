# 在terminal中使用 playwright codegen https://www.baidu.com/  自动生成代码
'''
页面导航：
    page.goto('网址') #跳转网页
    page.reload() #刷新页面
    page.go_back() #后退
    page.go_forward() #前进

页面内容：
    page.title() #网页标题
    page.url   #当前网址
    page.content()  #当前网页内容（HTML）

页面动作
    page.set_viewport_size({"width":,"height":})：#设置窗口大小
    page.screenshot(path='')  #截图
    page.evaluate   #执行JS代码
'''


from playwright.sync_api import Playwright, sync_playwright, expect
import time


def run(playwright: Playwright) -> None:

    # 必要的三行代码
    browser = playwright.chromium.launch(headless=False)  #不要无头，无头极易触发验证
    context = browser.new_context()
    page = context.new_page()


    page.goto("https://www.taobao.com/") #跳转页面


    # print(page.title())
    # print(page.url)
    # print(page.content())

    #
    # page.screenshot(path='1.png')#截图
    #
    # time.sleep(3)
    # page.set_viewport_size({"width":800,"height":500}) #设置窗口大小
    # time.sleep(3)
    # page.set_viewport_size({"width":600,"height":300}) #设置窗口大小

    # alert("系统提示")
    # page.evaluate('alert("系统提示")')
    # page.evaluate('location.href="https://qq.com"')  # JS网页跳转


    time.sleep(7)
    # ---------------------
    context.close()
    browser.close()


with sync_playwright() as playwright:
    run(playwright)
