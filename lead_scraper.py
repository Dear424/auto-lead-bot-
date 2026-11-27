import os
import time
import requests
from playwright.sync_api import sync_playwright

# ดึงค่า Webhook URL จาก GitHub Secrets (เพื่อความปลอดภัย)
WEBHOOK_URL = os.environ.get("APPS_SCRIPT_WEBHOOK_URL")

# รายการคำค้นหา (บอทจะสุ่มหรือวนลูปค้นหาให้)
SEARCH_QUERIES = [
    "คลินิกทันตกรรม นนทบุรี",
    "ร้านตัดผมชาย รังสิต",
    "อู่ซ่อมรถยนต์ บางนา"
]

def scrape_google_maps(query, max_results=15):
    leads = []
    with sync_playwright() as p:
        # เปิดเบราว์เซอร์แบบไร้หน้าต่าง (Headless) สำหรับรันบน GitHub Actions
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(locale="th-TH")
        page = context.new_page()

        print(f"🔍 กำลังค้นหา: {query}")
        page.goto(f"https://www.google.com/maps/search/{query}", timeout=60000)
        page.wait_for_selector('div[role="feed"]', timeout=30000)

        # เลื่อนหน้าจอลงเพื่อโหลดรายชื่อร้านค้าเพิ่ม
        feed = page.locator('div[role="feed"]')
        for _ in range(4):
            feed.evaluate("node => node.scrollBy(0, 1500)")
            time.sleep(2)

        # ดึงลิงก์ของแต่ละร้านค้า
        listings = page.locator('a[href*="/maps/place/"]').all()
        urls = list(dict.fromkeys([item.get_attribute("href") for item in listings if item.get_attribute("href")]))
        
        print(f"พบรายการทั้งหมด {len(urls)} แห่ง กำลังตรวจสอบข้อมูล...")

        for url in urls[:max_results]:
            try:
                page.goto(url, timeout=30000)
                time.sleep(2.5)

                # ดึงชื่อร้าน
                name_el = page.locator("h1.DUwDvf").first
                name = name_el.inner_text() if name_el.count() > 0 else ""
                if not name:
                    continue

                # เช็กว่ามีปุ่ม "เว็บไซต์" (Website) หรือไม่
                has_website = page.locator('a[data-item-id="authority"]').count() > 0

                if not has_website:
                    # ดึงเบอร์โทรศัพท์
                    phone_el = page.locator('button[data-item-id^="phone:tel:"]').first
                    phone = phone_el.get_attribute("data-item-id").replace("phone:tel:", "") if phone_el.count() > 0 else "ไม่มีเบอร์โทร"

                    # ดึงที่อยู่
                    addr_el = page.locator('button[data-item-id="address"]').first
                    address = addr_el.inner_text().strip() if addr_el.count() > 0 else "ไม่ระบุที่อยู่"

                    lead_data = {
                        "name": name,
                        "category": query,
                        "phone": phone,
                        "address": address,
                        "map_url": url
                    }
                    leads.append(lead_data)
                    print(f"✅ เจอเป้าหมาย (ยังไม่มีเว็บ): {name} | {phone}")
                else:
                    print(f"⏭️ ข้าม (มีเว็บแล้ว): {name}")

            except Exception as e:
                print(f"⚠️ ข้ามรายการเนื่องจากโหลดช้า: {e}")
                continue

        browser.close()
    return leads

def main():
    if not WEBHOOK_URL:
        print("❌ ไม่พบ APPS_SCRIPT_WEBHOOK_URL กรุณาตั้งค่าใน GitHub Secrets")
        return

    for query in SEARCH_QUERIES:
        results = scrape_google_maps(query, max_results=10)
        for lead in results:
            try:
                res = requests.post(WEBHOOK_URL, json=lead, timeout=15)
                print(f"📤 ส่งเข้า Sheets: {lead['name']} -> {res.text}")
                time.sleep(1)
            except Exception as e:
                print(f"❌ ส่งข้อมูลไม่สำเร็จ: {e}")

if __name__ == "__main__":
    main()
