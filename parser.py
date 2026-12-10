import requests
from bs4 import BeautifulSoup
from urllib.parse import quote, urlsplit, urlunsplit
import datetime
import time
import re
import html
import hashlib
import struct

BASE_URL = "https://100grn.com.ua/shop/"
MAX_PAGES = 300  # Полный обход каталога (остановится сам на последней странице)
TEST_LIMIT = 2   # Тестовый лимит товаров (поставь 0, когда проверишь и запустишь полный парсинг)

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

EXCLUDE_WORDS = (
    # Общие категории
    'одяг', 'одежда', 'взуття', 'обувь', 'гардероб', 'спецодяг', 'спецодежда',
    'термобілизна', 'термобелье', 'дощовик', 'дождевик',
    # Обувь
    'кросівки', 'кроссовки', 'кеди', 'кеды', 'черевики', 'ботинки',
    'напівчеревики', 'полуботинки', 'туфлі', 'туфли', 'мокасини', 'мокасины',
    'лофери', 'лоферы', 'сліпони', 'слипоны', 'балетки', 'сандалі', 'сандалии',
    'босоніжки', 'босоножки', 'шльопанці', 'шлепанцы', 'сланці', 'сланцы',
    "в'єтнамки", 'вьетнамки', 'капці', 'тапочки', 'тапки', 'чоботи', 'сапоги',
    'напівчоботи', 'полусапоги', 'ботфорти', 'ботфорты', 'уггі', 'угги',
    'дутики', 'берці', 'берцы', 'калоші', 'галоши', 'крокси', 'кроксы',
    'аквашузи', 'аквашузы', 'чешки',
    # Верхняя одежда и плечевые изделия
    'футболка', 'футболки', 'майка', 'майки', 'поло', 'кроп-топ', 'кроп топ',
    'худі', 'худи', 'світшот', 'світшоти', 'свитшот', 'свитшоты',
    'толстовка', 'толстовки', 'кофта', 'кофти', 'кофты',
    'светр', 'светри', 'свитер', 'свитера', 'джемпер', 'джемпери', 'джемперы',
    'пуловер', 'кардиган', 'кардигани', 'кардиганы', 'водолазка', 'водолазки',
    'лонгслів', 'лонслів', 'лонгслив', 'сорочка', 'сорочки', 'рубашка', 'рубашки',
    'вишиванка', 'вышиванка', 'блуза', 'блузка', 'блузки', 'туніка', 'туника',
    'піджак', 'пиджак', 'жакет', 'блейзер', 'жилет', 'жилети', 'жилетка', 'жилетки',
    'куртка', 'куртки', 'вітровка', 'ветровка', 'пуховик', 'пуховики',
    'пальто', 'напівпальто', 'полупальто', 'плащ', 'тренч', 'парка',
    'шуба', 'дублянка', 'дубленка', 'бомбер', 'анорак',
    # Низ, костюмы, платья
    'штани', 'брюки', 'джинси', 'джинсы', 'шорти', 'шорты',
    'бриджі', 'бриджи', 'капрі', 'капри', 'легінси', 'леггинсы',
    'лосини', 'лосины', 'тайтси', 'тайтсы', 'джогери', 'джоггеры', 'чіноси', 'чиносы',
    'спортивний костюм', 'спортивный костюм', 'сукня', 'сукні', 'платье', 'платья',
    'сарафан', 'сарафани', 'сарафаны', 'спідниця', 'спідниці', 'юбка', 'юбки',
    'комбінезон', 'комбінезони', 'комбинезон', 'комбинезоны',
    'напівкомбінезон', 'полукомбинезон',
    # Бельё, носки, домашняя одежда, головные уборы
    'піжама', 'піжами', 'пижама', 'пижамы', 'халат', 'халати', 'халаты',
    'нічна сорочка', 'ночная сорочка', 'ночнушка', 'кігурумі', 'кигуруми',
    'шкарпетки', 'носки', 'підслідники', 'подследники', 'гольфи', 'гольфы',
    'колготки', 'колготи', 'панчохи', 'чулки', 'білизна', 'белье',
    'труси', 'трусы', 'боксерки', 'боксери', 'плавки', 'купальник', 'купальники',
    'бюстгальтер', 'бюстгальтеры', 'ліфчик', 'лифчик',
    'шапка', 'шапки', 'кепка', 'кепки', 'бейсболка', 'бейсболки',
    'панама', 'панамы', 'балаклава', 'шарф', 'шарфи', 'шарфы', 'снуд',
    'рукавички', 'перчатки', 'рукавиці', 'варежки', 'мітенки', 'митенки'
)

EXCLUDE_URL_SLUGS = (
    'odyah', 'odezhda', 'vzuttya', 'obuv', 'krosivk', 'krossovk',
    'futbolk', 'kurtk', 'shtany', 'bryuk', 'dzhyns', 'dzhins',
    'sukn', 'platye', 'spidnyts', 'yubk', 'svetr', 'sviter',
    'khudi', 'svitshot', 'cherevyk', 'botink', 'tufl', 'sandal',
    'bosonizhk', 'bosonozhk', 'chobot', 'sapog', 'shkarpetk',
    'noski', 'bilyzn', 'trusy', 'byustgalter', 'pizham', 'khalat',
    'kombinezon', 'kupalnyk', 'kupalnik', 'shapka', 'kepka', 'sharf'
)

EXCLUDE_PATTERN = re.compile(
    r'(?<![а-яіїєґa-z0-9])(?:' + '|'.join(re.escape(w) for w in EXCLUDE_WORDS) + r')(?![а-яіїєґa-z0-9])',
    re.IGNORECASE
)

def is_service_text(text):
    t = text.strip().lower()
    if len(t) < 4:
        return True
    return any(word in t for word in STOP_WORDS)

def is_excluded_item(name, link=""):
    if name and EXCLUDE_PATTERN.search(name):
        return True
    if link:
        link_lower = link.lower()
        if any(slug in link_lower for slug in EXCLUDE_URL_SLUGS):
            return True
    return False

def encode_url(url):
    if not url:
        return ""
    parts = urlsplit(url)
    encoded_path = quote(parts.path, safe='/%:@!$&\'()*+,;=')
    return urlunsplit((parts.scheme, parts.netloc, encoded_path, parts.query, parts.fragment))

def solve_eco_pow(html_text):
    solve_m = re.search(r"solve\(\s*['\"]([^'\"]+)['\"]\s*,\s*(\d+)", html_text)
    loc_m = re.search(r"location\.replace\(\s*['\"]([^'\"]+)['\"]\s*\+\s*n", html_text)
    if not solve_m or not loc_m:
        return None, None

    seed = solve_m.group(1)
    difficulty = int(solve_m.group(2))
    raw_path = loc_m.group(1).replace('\\u0026', '&').replace('&amp;', '&')

    n = 0
    prefix = seed.encode('latin1') + b':'
    shift = 32 - difficulty
    while True:
        digest = hashlib.sha256(prefix + str(n).encode('latin1')).digest()
        word0 = struct.unpack('>I', digest[:4])[0]
        if difficulty <= 0 or (word0 >> shift) == 0:
            break
        n += 1

    redirect_url = "https://100grn.com.ua" + raw_path + str(n) if raw_path.startswith('/') else raw_path + str(n)
    return redirect_url, n

def fetch_page(session, url, retries=2):
    for attempt in range(retries + 1):
        try:
            res = session.get(url, timeout=30)
            if res.status_code == 200 and '__eco_catalog_challenge' in res.text:
                redirect_url, pow_n = solve_eco_pow(res.text)
                if redirect_url:
                    print(f"   🔓 Защита PoW решена (n={pow_n}). Переходим по проверочной ссылке...")
                    time.sleep(0.6)
                    res = session.get(redirect_url, timeout=30)
            return res
        except Exception as e:
            if attempt < retries:
                time.sleep(3)
            else:
                raise e

def find_cards(soup):
    # 1. Стандартные классы карточек
    items = soup.select('li.catalog-grid__item, .catalog-grid__item, .catalogCard-view, .catalogCard')
    if items:
        return items

    # 2. Поиск сетки через маркеры товара ([data-product-id] или .product-modifications)
    markers = soup.select('[data-product-id], .product-modifications')
    best_siblings = []
    for m in markers:
        curr = m.parent
        while curr and curr.name not in ['body', 'html', 'section', 'main']:
            txt = curr.get_text(" ", strip=True)
            has_img = curr.find('img') is not None
            has_price = re.search(r'\d[\d\s]*(?:[.,]\d+)?\s*₴', txt) is not None
            has_link = curr.find('a', href=True) is not None
            if has_img and has_price and has_link and curr.parent:
                siblings = [
                    child for child in curr.parent.find_all(recursive=False)
                    if child.find('img') is not None
                    and child.find('a', href=True) is not None
                    and re.search(r'\d[\d\s]*(?:[.,]\d+)?\s*₴', child.get_text(" ", strip=True)) is not None
                ]
                if len(siblings) > len(best_siblings):
                    best_siblings = siblings
                break
            curr = curr.parent

    if best_siblings:
        return best_siblings

    # 3. Резервный поиск по цене со знаком '₴'
    price_nodes = soup.find_all(string=re.compile(r'\d[\d\s]*(?:[.,]\d+)?\s*₴'))
    for pn in price_nodes:
        curr = pn.parent
        while curr and curr.name not in ['body', 'html', 'section', 'main']:
            if curr.find('img') is not None and curr.find('a', href=True) is not None and curr.parent:
                siblings = [
                    child for child in curr.parent.find_all(recursive=False)
                    if child.find('img') is not None
                    and child.find('a', href=True) is not None
                    and re.search(r'\d[\d\s]*(?:[.,]\d+)?\s*₴', child.get_text(" ", strip=True)) is not None
                ]
                if len(siblings) > len(best_siblings):
                    best_siblings = siblings
                break
            curr = curr.parent

    return best_siblings

def extract_specs_from_container(container):
    params = []
    seen = set()
    if not container:
        return params

    # Вариант 1: Таблица <tr>
    for row in container.select('tr'):
        cells = row.find_all(['th', 'td'], recursive=False)
        if len(cells) >= 2:
            k = cells[0].get_text(" ", strip=True).rstrip(':').strip()
            v = cells[1].get_text(" ", strip=True).strip()
            if k and v and len(k) < 100 and (k, v) not in seen:
                seen.add((k, v))
                params.append((k, v))
    if params:
        return params

    # Вариант 2: Список определений <dt>/<dd>
    dts = container.find_all('dt')
    dds = container.find_all('dd')
    if dts and len(dts) == len(dds):
        for dt, dd in zip(dts, dds):
            k = dt.get_text(" ", strip=True).rstrip(':').strip()
            v = dd.get_text(" ", strip=True).strip()
            if k and v and len(k) < 100 and (k, v) not in seen:
                seen.add((k, v))
                params.append((k, v))
        if params:
            return params

    # Вариант 3: Блочные строки (<div> / <li>), внутри которых 2 дочерних элемента (ключ и значение)
    direct_children = [c for c in container.find_all(recursive=False) if c.get_text(strip=True)]
    for row in direct_children:
        cols = [c for c in row.find_all(recursive=False) if c.get_text(strip=True)]
        if len(cols) == 2:
            k = cols[0].get_text(" ", strip=True).rstrip(':').strip()
            v = cols[1].get_text(" ", strip=True).strip()
            if k and v and len(k) < 100 and len(v) < 250 and (k, v) not in seen:
                seen.add((k, v))
                params.append((k, v))
    if params:
        return params

    # Вариант 4: Плоская CSS-сетка (парные <div>Ключ</div><div>Значение</div> подряд)
    if 2 <= len(direct_children) <= 60 and len(direct_children) % 2 == 0:
        pair_params = []
        valid_pairs = True
        for i in range(0, len(direct_children), 2):
            k = direct_children[i].get_text(" ", strip=True).rstrip(':').strip()
            v = direct_children[i + 1].get_text(" ", strip=True).strip()
            if not k or not v or len(k) > 80 or len(v) > 200:
                valid_pairs = False
                break
            pair_params.append((k, v))
        if valid_pairs and pair_params:
            return pair_params

    return params

def format_clean_description(elem):
    if not elem:
        return ""
    clone = BeautifulSoup(str(elem), 'html.parser')
    for garbage in clone.select('script, style, button, form, svg, iframe'):
        garbage.decompose()
    for br in clone.find_all('br'):
        br.replace_with('\n')
    for li in clone.find_all('li'):
        li_text = li.get_text(" ", strip=True)
        if li_text:
            li.replace_with(f"\n- {li_text}")
    for block in clone.find_all(['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
        block.append('\n')

    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in clone.get_text().splitlines()]
    lines = [line for line in lines if line]
    if lines and lines[0].lower().rstrip(':') in ('опис', 'описание', 'опис товару', 'описание товара'):
        lines = lines[1:]
    return "\n".join(lines).strip()

def parse_product_details(session, url):
    description = ""
    params = []
    vendor_code = ""
    if not url:
        return description, params, vendor_code

    try:
        res = fetch_page(session, url)
        if res.status_code != 200:
            return description, params, vendor_code

        soup = BeautifulSoup(res.text, 'html.parser')

        # 0. Артикул товара
        art_node = soup.find(string=re.compile(r'Артикул\s*:', re.I))
        if art_node:
            parent_txt = art_node.parent.get_text(" ", strip=True)
            art_m = re.search(r'Артикул\s*:\s*([^\s|,;]+)', parent_txt, re.I)
            if art_m:
                vendor_code = art_m.group(1).strip()

        # 1. Ищем заголовок "Характеристики" на странице и извлекаем соседний блок со списком
        spec_box = None
        for text_node in soup.find_all(string=re.compile(r'^\s*характеристики\s*:?\s*$', re.I)):
            heading_el = text_node.parent
            if not heading_el or heading_el.name in ('script', 'style', 'title'):
                continue
            if heading_el.name in ('span', 'strong', 'b', 'em') and not heading_el.find_next_sibling():
                heading_el = heading_el.parent

            candidates = []
            if heading_el:
                sib = heading_el.find_next_sibling()
                if sib:
                    candidates.append(sib)
                if heading_el.parent:
                    p_sib = heading_el.parent.find_next_sibling()
                    if p_sib:
                        candidates.append(p_sib)

            for cand in candidates:
                extracted = extract_specs_from_container(cand)
                if extracted:
                    params = extracted
                    spec_box = cand
                    break
            if params:
                break

        # 2. Описание товара: сначала структурно (блок сразу после блока характеристик), затем по классам
        desc_candidates = []
        if spec_box:
            if spec_box.find_next_sibling():
                desc_candidates.append(spec_box.find_next_sibling())
            if spec_box.parent and spec_box.parent.find_next_sibling():
                desc_candidates.append(spec_box.parent.find_next_sibling())

        desc_candidates.extend(soup.select(
            '[itemprop="description"], .product-description, .product__description, '
            '.product-about__description, .product-info__description, '
            '.user-content, .ck-content, .editor-content, .text-editor, '
            '.product-text, .product__text, [class*="product-desc"], [class*="product__desc"], '
            '#description, [data-tab="description"]'
        ))

        for cand in desc_candidates:
            if not cand or cand == spec_box:
                continue
            cand_text = cand.get_text(" ", strip=True)
            if len(cand_text) < 40:
                continue
            if any(stop in cand_text for stop in ('Залиште свій відгук', 'КУПИТИ', 'Купить')):
                continue
            if params and cand_text.startswith(params[0][0]):
                continue

            formatted = format_clean_description(cand)
            if len(formatted) >= 40:
                description = formatted
                break

    except Exception as e:
        print(f"      ⚠️ Не удалось спарсить детали {url}: {e}")

    return description, params, vendor_code

session = requests.Session()
session.headers.update(HEADERS)

offers_xml = ""
seen_ids = set()
total_collected = 0
total_skipped = 0
current_url = BASE_URL

mode_label = f"ТЕСТОВЫЙ РЕЖИМ (лимит: {TEST_LIMIT} шт.)" if TEST_LIMIT else f"ПОЛНЫЙ ПАРСИНГ (макс. страниц: {MAX_PAGES})"
print(f"🚀 Старт 100grn.com.ua — {mode_label}...")

for page in range(1, MAX_PAGES + 1):
    if not current_url or (TEST_LIMIT and total_collected >= TEST_LIMIT):
        break

    try:
        print(f"\n⏳ Страница {page}: {current_url}")
        res = fetch_page(session, current_url)

        if res.status_code != 200:
            print(f"   ❌ Страница недоступна (код {res.status_code}). Останавливаем обход.")
            break

        soup = BeautifulSoup(res.text, 'html.parser')
        items = find_cards(soup)

        print(f"   📡 Статус: {res.status_code} | Карточек на странице: {len(items)}")
        if not items:
            print("   🏁 Товары закончились.")
            break

        page_added = 0
        for idx, item in enumerate(items):
            if TEST_LIMIT and total_collected >= TEST_LIMIT:
                break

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
                img_src = encode_url(src)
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
                    full_link = "https://100grn.com.ua" + href if href.startswith('/') else href
                    link = encode_url(full_link)
                    break
                elif not link and href.startswith('/'):
                    link = encode_url("https://100grn.com.ua" + href)

            if not name and img_alt and not is_service_text(img_alt):
                name = img_alt

            # Фильтр: отсекаем одежду и обувь до захода на страницу товара
            if is_excluded_item(name, link):
                total_skipped += 1
                continue

            # 3. Стабильный ID товара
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
            price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)\s*₴', price_text)
            if not price_match and price_elem:
                price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)', price_text)
            price = re.sub(r'\s+', '', price_match.group(1)).replace(',', '.') if price_match else "0"

            if not prod_id or prod_id in seen_ids:
                continue

            if price != "0" and name:
                # 5. Заходим на страницу товара за описанием, характеристиками и артикулом
                description, params, vendor_code = parse_product_details(session, link)
                time.sleep(0.3)

                if TEST_LIMIT or (idx == 0 and page in (1, 2)):
                    print(f"   🔎 Товар #{total_collected + 1}: id='{prod_id}' | арт='{vendor_code}' | опис={len(description)} симв. | хар-к={len(params)}")

                vendor_xml = f"\n            <vendorCode>{html.escape(vendor_code)}</vendorCode>" if vendor_code else ""
                desc_xml = f"\n            <description>{html.escape(description)}</description>" if description else ""
                params_xml = ""
                for p_name, p_val in params:
                    params_xml += f'\n            <param name="{html.escape(p_name)}">{html.escape(p_val)}</param>'

                seen_ids.add(prod_id)
                offers_xml += f"""
        <offer id="{html.escape(prod_id)}" available="true">
            <url>{html.escape(link)}</url>
            <price>{price}</price>
            <picture>{html.escape(img_src)}</picture>
            <name>{html.escape(name)}</name>{vendor_xml}{desc_xml}{params_xml}
        </offer>"""
                total_collected += 1
                page_added += 1

        print(f"   📦 Добавлено уникальных со стр. {page}: {page_added} (Всего: {total_collected} | Отсеяно: {total_skipped})")

        if TEST_LIMIT and total_collected >= TEST_LIMIT:
            print(f"   🛑 Достигнут тестовый лимит ({TEST_LIMIT} шт.). Останавливаем обход.")
            break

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
                current_url = f"https://100grn.com.ua/shop/page-{next_page_num}/"

            session.headers.update({'Referer': res.url})
            time.sleep(1.5)

    except Exception as e:
        print(f"   ❌ Ошибка на странице {page}: {e}")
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

print(f"\n🎉 Парсинг завершен! Собрано товаров: {total_collected} | Отсеяно (одежда/обувь): {total_skipped}")

if TEST_LIMIT:
    print("\n--- РЕЗУЛЬТАТ ТЕСТОВОГО XML ---")
    print(offers_xml)
