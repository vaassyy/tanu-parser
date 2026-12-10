import requests
from bs4 import BeautifulSoup
import datetime
import time
import re
import html
import hashlib

BASE_URL = "https://100grn.com.ua/shop/zvichayna-tsina/"

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'uk-UA,uk;q=0.9,ru;q=0.8,en-US;q=0.7',
    'Referer': 'https://100grn.com.ua/'
}

offers_xml = ""
seen_ids = set()
total_collected = 0
current_url = BASE_URL

print("🚀 Старт парсингу 100grn.com.ua...")

# Тестовий прогін: перші 2 сторінки
for page in range(1, 3):
    if not current_url:
        break

    try:
        print(f"\n⏳ Завантаження сторінки {page}: {current_url}")
        res = requests.get(current_url, headers=HEADERS, timeout=30)
        print(f"   📡 Статус відповіді: {res.status_code}")

        if res.status_code != 200:
            print(f"   ❌ Сторінка недоступна (код {res.status_code})")
            break

        soup = BeautifulSoup(res.text, 'html.parser')

        # Шукаємо повний контейнер картки товару (де є і фото, і ціна)
        items = soup.select('li.catalog-grid__item, .catalog-grid__item, .catalogCard-view, .catalogCard')

        if not items:
            markers = soup.select('[data-product-id], .product-modifications')
            candidates = []
            for m in markers:
                curr = m.parent
                while curr and curr.name not in ['body', 'html', 'ul', 'section']:
                    has_img = curr.find('img') is not None
                    has_price = re.search(r'(?:₴|грн)', curr.get_text(" ", strip=True), re.I) is not None
                    if has_img and has_price:
                        if curr not in candidates:
                            candidates.append(curr)
                        break
                    curr = curr.parent
            items = candidates

        print(f"   ✅ Знайдено карток товарів: {len(items)}")
        if not items:
            break

        for idx, item in enumerate(items):
            # 1. Назва та посилання
            title_link = item.select_one('.catalogCard-title a, .catalog-grid__title a, a[title][href]')
            if not title_link:
                for a in item.select('a[href]'):
                    txt = a.get_text(strip=True)
                    if len(txt) > 5 and not re.search(r'(₴|грн|купити|купить)', txt, re.I):
                        title_link = a
                        break

            name = ""
            link = ""
            if title_link:
                name = (title_link.get('title') or title_link.get_text(strip=True)).strip()
                link = title_link.get('href', '').strip()
                if link.startswith('/'):
                    link = "https://100grn.com.ua" + link

            # 2. Стабільний ID товару
            prod_id = (item.get('data-product-id') or item.get('data-id') or "").strip()
            if not prod_id:
                id_holder = item.select_one('[data-product-id], [data-id]')
                if id_holder:
                    prod_id = (id_holder.get('data-product-id') or id_holder.get('data-id') or "").strip()
            if not prod_id and link:
                prod_id = hashlib.md5(link.encode('utf-8')).hexdigest()[:10]

            # 3. Артикул
            vendor_code = ""
            code_elem = item.select_one('.catalogCard-code, [class*="code"], [class*="sku"], [class*="article"]')
            if code_elem:
                vendor_code = re.sub(r'^(Артикул|Код)[:\s]*', '', code_elem.get_text(strip=True), flags=re.I).strip()

            # 4. Ціна (підтримка '₴' та 'грн')
            price_elem = item.select_one('.catalogCard-price, .catalog-grid__price, [class*="price"], [class*="cost"]')
            price_text = price_elem.get_text(" ", strip=True) if price_elem else item.get_text(" ", strip=True)
            price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)\s*(?:₴|грн\.?)', price_text, re.I)
            if not price_match and price_elem:
                price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)', price_text)
            price = re.sub(r'\s+', '', price_match.group(1)).replace(',', '.') if price_match else "0"

            # 5. Фото
            img_elem = item.select_one('img.catalogCard-img, img')
            img_src = ""
            if img_elem:
                img_src = (
                    img_elem.get('data-src') or
                    img_elem.get('data-lazy-src') or
                    img_elem.get('src') or ""
                ).strip()
                if img_src.startswith('/'):
                    img_src = "https://100grn.com.ua" + img_src

            # Діагностика першої картки
            if page == 1 and idx == 0:
                print(f"   🔎 Приклад 1-го товару: id='{prod_id}' | name='{name[:40]}' | price='{price}' | img='{bool(img_src)}'")
                if not name or price == "0":
                    print("   ⚠️ HTML 1-ї картки:")
                    print(str(item)[:1000])

            if not prod_id or prod_id in seen_ids:
                continue

            if price != "0" and name:
                seen_ids.add(prod_id)
                vendor_tag = f"\n            <vendorCode>{html.escape(vendor_code)}</vendorCode>" if vendor_code else ""
                offers_xml += f"""
        <offer id="{html.escape(prod_id)}" available="true">
            <url>{html.escape(link)}</url>
            <price>{price}</price>
            <picture>{html.escape(img_src)}</picture>
            <name>{html.escape(name)}</name>{vendor_tag}
        </offer>"""
                total_collected += 1

        # Пошук наступної сторінки (page=2, page=3 тощо)
        next_page_num = page + 1
        next_link = soup.select_one('link[rel="next"]')
        if not next_link:
            next_link = soup.find('a', href=re.compile(rf'(?:^|[/?&;])page={next_page_num}(?:[/?&;#]|$)'))

        if next_link and next_link.get('href'):
            next_href = next_link['href'].strip()
            current_url = "https://100grn.com.ua" + next_href if next_href.startswith('/') else next_href
        else:
            print("   ℹ️ Посилання на наступну сторінку не знайдено.")
            current_url = ""

        time.sleep(2)

    except Exception as e:
        print(f"   ❌ Помилка на сторінці {page}: {e}")
        break

current_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
final_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<yml_catalog date="{current_time}">
    <shop>
        <name>100GRN</name>
        <company>100GRN</company>
        <url>https://100grn.com.ua/</url>
        <currencies>
            <currency id="UAH" rate="1"/>
        </currencies>
        <offers>{offers_xml}
        </offers>
    </shop>
</yml_catalog>
"""

with open("feed.xml", "w", encoding="utf-8") as f:
    f.write(final_xml)

print(f"\n🎉 Тест завершено! Успішно зібрано товарів: {total_collected}")
