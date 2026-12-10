import requests
from bs4 import BeautifulSoup
import datetime
import time
import re
import html
import hashlib

BASE_URL = "https://100grn.com.ua/shop/"

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'uk-UA,uk;q=0.9,ru;q=0.8,en-US;q=0.7',
    'Referer': 'https://100grn.com.ua/'
}

offers_xml = ""
seen_ids = set()
total_collected = 0

print("🚀 Старт парсингу 100grn.com.ua...")

# Тестовий прогін: перші 2 сторінки каталогу
for page in range(1, 3):
    page_url = BASE_URL if page == 1 else f"{BASE_URL}page/{page}/"
    
    try:
        print(f"\n⏳ Завантаження сторінки {page}: {page_url}")
        res = requests.get(page_url, headers=HEADERS, timeout=30)
        print(f"   📡 Статус відповіді сервера: {res.status_code}")
        
        if res.status_code != 200:
            print(f"   ❌ Сторінка недоступна (код {res.status_code}). Початок відповіді:")
            print(res.text[:300])
            break
            
        soup = BeautifulSoup(res.text, 'html.parser')
        page_title = soup.title.string.strip() if soup.title and soup.title.string else "Без заголовка"
        print(f"   📄 Заголовок сторінки: {page_title}")
        
        # Селектори під WooCommerce (/shop/) + запасні варіанти
        items = soup.select('ul.products li.product, .products .product, .product-grid-item, .catalogCard')
        
        if not items:
            print("   ⚠️ Товари не знайдено за стандартними селекторами.")
            classes = []
            for tag in soup.find_all(['li', 'div'], class_=True):
                classes.extend(tag.get('class', []))
            top_classes = sorted(set(classes), key=classes.count, reverse=True)[:15]
            print(f"   🔍 Класи на сторінці: {top_classes}")
            break
            
        print(f"   ✅ Знайдено карток товарів: {len(items)}")
        
        for item in items:
            # 1. Назва
            name_elem = item.select_one('.woocommerce-loop-product__title, .wd-entities-title, h2, h3, .product-title, .title')
            name = name_elem.get_text(strip=True) if name_elem else ""
            
            # 2. Посилання
            link_elem = item.select_one('a.woocommerce-LoopProduct-link, a[href*="/product/"], a')
            link = link_elem['href'].strip() if link_elem and link_elem.has_attr('href') else ""
            if link.startswith('/'):
                link = "https://100grn.com.ua" + link
                
            # 3. Стабільний ID товару (щоб не з'їжджав в AI_Cache при додаванні новинок)
            prod_id = ""
            btn = item.select_one('[data-product_id]')
            if btn and btn.has_attr('data-product_id'):
                prod_id = str(btn['data-product_id']).strip()
            elif link:
                prod_id = hashlib.md5(link.encode('utf-8')).hexdigest()[:10]
            
            if not prod_id or prod_id in seen_ids:
                continue
            seen_ids.add(prod_id)
            
            # 4. Ціна (якщо є акція, беремо актуальну з тегу <ins>)
            price_elem = item.select_one('.price ins .amount, .price .amount, .price, [class*="price"]')
            price_text = price_elem.get_text(strip=True) if price_elem else "0"
            price_clean = re.sub(r'\s+', '', price_text).replace(',', '.')
            price_match = re.search(r'\d+(?:\.\d+)?', price_clean)
            price = price_match.group(0) if price_match else "0"
            
            # 5. Фото (обхід lazy-load + видалення суфікса мініатюри -300x300 для повного розміру)
            img_elem = item.select_one('img')
            img_src = ""
            if img_elem:
                img_src = (
                    img_elem.get('data-src') or 
                    img_elem.get('data-lazy-src') or 
                    img_elem.get('src') or ""
                ).strip()
                if img_src.startswith('/'):
                    img_src = "https://100grn.com.ua" + img_src
                img_src = re.sub(r'-\d+x\d+(?=\.[a-zA-Z]{3,4}$)', '', img_src)
            
            if price != "0" and name:
                offers_xml += f"""
        <offer id="{prod_id}" available="true">
            <url>{html.escape(link)}</url>
            <price>{price}</price>
            <picture>{html.escape(img_src)}</picture>
            <name>{html.escape(name)}</name>
        </offer>"""
                total_collected += 1
                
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
