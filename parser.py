import requests
from bs4 import BeautifulSoup
import datetime
import time
import re
import html
import hashlib

BASE_URL = "https://100grn.com.ua/shop/"
MAX_PAGES = 2  # Лимит для теста (потом поменяем на 300)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'uk-UA,uk;q=0.9,ru;q=0.8,en-US;q=0.7',
    'Referer': 'https://100grn.com.ua/'
}

STOP_WORDS = (
    'обране', 'избранное', 'порівняти', 'сравнить', 'купити', 'купить',
    'кошик', 'корзин', 'перегляд', 'просмотр', 'наявності', 'наличии',
    'детальніше', 'подробнее', 'замовити', 'заказать'
)

def is_service_text(text):
    t = text.strip().lower()
    if len(t) < 4:
        return True
    return any(word in t for word in STOP_WORDS)

def find_cards(soup):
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
    return items

def extract_html_from_json(obj):
    if isinstance(obj, str) and ('<' in obj and '>' in obj):
        return obj
    if isinstance(obj, dict):
        for v in obj.values():
            res = extract_html_from_json(v)
            if res:
                return res
    if isinstance(obj, list):
        for v in obj:
            res = extract_html_from_json(v)
            if res:
                return res
    return ""

session = requests.Session()
session.headers.update(HEADERS)

offers_xml = ""
seen_ids = set()
total_collected = 0
current_url = BASE_URL

print(f"🚀 Старт тестового парсинга 100grn.com.ua (лимит: {MAX_PAGES} стр.)...")

for page in range(1, MAX_PAGES + 1):
    if not current_url:
        break

    try:
        print(f"\n⏳ Страница {page}: {current_url}")
        res = session.get(current_url, timeout=30)
        print(f"   📡 Статус: {res.status_code} | Длина ответа: {len(res.text)} симв.")

        if res.status_code != 200:
            print(f"   ❌ Страница недоступна (код {res.status_code})")
            break

        soup = BeautifulSoup(res.text, 'html.parser')
        items = find_cards(soup)

        # Если на 2-й странице пусто — проверяем AJAX-запрос
        if not items and page > 1:
            title = soup.title.string.strip() if soup.title and soup.title.string else "Без заголовка"
            print(f"   ⚠️ Обычный GET вернул 0 карточек (Title: '{title}')")

            xhr_headers = {
                'X-Requested-With': 'XMLHttpRequest',
                'Accept': 'application/json, text/javascript, */*; q=0.01'
            }
            res_xhr = session.get(current_url, headers=xhr_headers, timeout=30)
            print(f"   🔄 AJAX-запрос: статус {res_xhr.status_code} | длина {len(res_xhr.text)} симв.")

            raw_xhr = res_xhr.text.strip()
            if raw_xhr.startswith('{'):
                data = res_xhr.json()
                print(f"   📦 JSON ключи ответа: {list(data.keys())}")
                html_chunk = extract_html_from_json(data)
                if html_chunk:
                    soup = BeautifulSoup(html_chunk, 'html.parser')
                    items = find_cards(soup)
            else:
                soup_xhr = BeautifulSoup(raw_xhr, 'html.parser')
                items = find_cards(soup_xhr)
                if items:
                    soup = soup_xhr

            if not items:
                clean_preview = re.sub(r'\s+', ' ', res.text)[:450]
                print(f"   🔍 Фрагмент обычного ответа стр. 2: {clean_preview}")

        print(f"   ✅ Найдено карточек на странице: {len(items)}")
        if not items:
            break

        page_added = 0
        for idx, item in enumerate(items):
            # 1. Фото
            img_src = ""
            img_alt = ""
            for img in item.select('img'):
                src = (
                    img.get('data-src') or
                    img.get('data-lazy-src') or
                    img.get('src') or ""
                ).strip()
                if not src or src.startswith('data:') or src.lower().endswith('.svg'):
                    continue
                if src.startswith('/'):
                    src = "https://100grn.com.ua" + src
                img_src = src
                img_alt = (img.get('alt') or img.get('title') or "").strip()
                if '/Media/' in src or '/content/images/' in src:
                    break

            # 2. Название и ссылка
            name = ""
            link = ""
            for a in item.select('a[href]'):
                href = a.get('href', '').strip()
                if not href or href == '#' or href.startswith('javascript:'):
                    continue
                if any(x in href.lower() for x in ('wishlist', 'favorite', 'compare', 'cart', 'login')):
                    continue

                cand_title = (a.get('title') or "").strip()
                cand_text = a.get_text(" ", strip=True)
                cand_name = cand_title if (cand_title and not is_service_text(cand_title)) else cand_text

                if not is_service_text(cand_name):
                    name = cand_name
                    link = "https://100grn.com.ua" + href if href.startswith('/') else href
                    break
                elif not link and href.startswith('/'):
                    link = "https://100grn.com.ua" + href

            if not name and img_alt and not is_service_text(img_alt):
                name = img_alt

            # 3. ID товара
            prod_id = (item.get('data-product-id') or item.get('data-id') or "").strip()
            if not prod_id:
                id_holder = item.select_one('[data-product-id], [data-id]')
                if id_holder:
                    prod_id = (id_holder.get('data-product-id') or id_holder.get('data-id') or "").strip()
            if not prod_id and link:
                prod_id = hashlib.md5(link.encode('utf-8')).hexdigest()[:10]

            # 4. Цена
            price_elem = item.select_one('.catalogCard-price, .catalog-grid__price, [class*="price"], [class*="cost"]')
            price_text = price_elem.get_text(" ", strip=True) if price_elem else item.get_text(" ", strip=True)
            price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)\s*(?:₴|грн\.?)', price_text, re.I)
            if not price_match and price_elem:
                price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)', price_text)
            price = re.sub(r'\s+', '', price_match.group(1)).replace(',', '.') if price_match else "0"

            if idx == 0:
                print(f"   🔎 Пример 1-го товара стр. {page}: id='{prod_id}' | name='{name}' | price='{price}'")

            if not prod_id or prod_id in seen_ids:
                continue

            if price != "0" and name:
                seen_ids.add(prod_id)
                offers_xml += f"""
        <offer id="{html.escape(prod_id)}" available="true">
            <url>{html.escape(link)}</url>
            <price>{price}</price>
            <picture>{html.escape(img_src)}</picture>
            <name>{html.escape(name)}</name>
        </offer>"""
                total_collected += 1
                page_added += 1

        print(f"   📦 Добавлено уникальных товаров со стр. {page}: {page_added}")

        if page < MAX_PAGES:
            next_page_num = page + 1
            next_link = (
                soup.find('a', href=re.compile(rf'(?:page[=-]{next_page_num})(?:[/?&;#]|$)', re.I)) or
                soup.select_one('link[rel="next"], a[rel="next"]')
            )
            if next_link and next_link.get('href'):
                next_href = next_link['href'].strip()
                current_url = "https://100grn.com.ua" + next_href if next_href.startswith('/') else next_href
            else:
                current_url = ""

            session.headers.update({'Referer': res.url})
            time.sleep(2)

    except Exception as e:
        print(f"   ❌ Ошибка на странице {page}: {e}")
        break

# Проверка наличия sitemap.xml как резервного источника всех ссылок
try:
    sm = session.get("https://100grn.com.ua/sitemap.xml", timeout=15)
    print(f"\n🗺️ Проверка sitemap.xml: статус {sm.status_code} | длина {len(sm.text)} симв.")
    if sm.status_code == 200:
        sm_preview = re.sub(r'\s+', ' ', sm.text)[:300]
        print(f"   Начало sitemap.xml: {sm_preview}")
except Exception as e:
    print(f"\n🗺️ Sitemap недоступен: {e}")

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

print(f"\n🎉 Тест завершен! Всего собрано уникальных товаров: {total_collected}")
