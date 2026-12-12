import requests
from bs4 import BeautifulSoup
from urllib.parse import quote, urlsplit, urlunsplit
import xml.etree.ElementTree as ET
import datetime
import time
import re
import html
import hashlib
import struct
import json
import os

BASE_URL = "https://100grn.com.ua/shop/"
FEED_FILE = "feed.xml"
MAX_PAGES = 500        # Полный обход каталога (остановится сам на последней странице)
TEST_LIMIT = 0         # 0 = полный проход; >0 = тестовый проход на N товаров
SAVE_EVERY_PAGES = 15  # Промежуточное сохранение feed.xml каждые N страниц

# False = быстрый режим (обновляем цены/наличие старых + парсим только новинки)
# True  = принудительно перепарсить карточки всех товаров заново
FULL_REFRESH = os.environ.get("FULL_REFRESH", "0") == "1"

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

def normalize_img_url(src):
    if not src:
        return ""
    src = src.strip()
    if src.startswith('data:') or src.lower().endswith('.svg'):
        return ""
    if src.startswith('//'):
        src = 'https:' + src
    elif src.startswith('/'):
        src = 'https://100grn.com.ua' + src
    if not src.startswith('http'):
        return ""
    lower = src.lower()
    if any(bad in lower for bad in ('/logo', '/icon', 'payment', 'visa', 'mastercard', 'placeholder', 'no-photo', 'no_image')):
        return ""
    return encode_url(src)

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
    items = soup.select('li.catalog-grid__item, .catalog-grid__item, .catalogCard-view, .catalogCard')
    if items:
        return items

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

def detect_card_availability(item, fallback=True):
    card_text = item.get_text(" ", strip=True).lower()
    if any(phrase in card_text for phrase in (
        'немає в наявності', 'нет в наличии', 'товар закінчився', 'очікується надходження'
    )):
        return False
    classes_str = " ".join(item.get("class", [])).lower()
    if any(cls in classes_str for cls in ('out-of-stock', 'out_of_stock', 'not-available', 'unavailable', 'sold-out')):
        return False
    if item.find(string=re.compile(r'(?:купити|купить|в\s*кошик|в\s*корзину)', re.I)):
        return True
    return fallback

def extract_specs_from_container(container):
    params = []
    seen = set()
    if not container:
        return params

    def add_pair(k, v):
        k = re.sub(r'\s+', ' ', k).strip(' :;—–-•')
        v = re.sub(r'\s+', ' ', v).strip(' ;')
        if not k or not v:
            return
        if k.lower() in ('артикул', 'код товару', 'код', 'ціна', 'цена', 'наявність', 'наличие'):
            return
        if len(k) < 100 and len(v) < 250 and k.lower() not in seen:
            seen.add(k.lower())
            params.append((k, v))

    # Вариант 1: Таблица <tr>
    for row in container.select('tr'):
        cells = row.find_all(['th', 'td'], recursive=False)
        if len(cells) >= 2:
            add_pair(cells[0].get_text(" ", strip=True), cells[1].get_text(" ", strip=True))
    if params:
        return params

    # Вариант 2: Список определений <dt>/<dd>
    dts = container.find_all('dt')
    dds = container.find_all('dd')
    if dts and len(dts) == len(dds):
        for dt, dd in zip(dts, dds):
            add_pair(dt.get_text(" ", strip=True), dd.get_text(" ", strip=True))
        if params:
            return params

    # Вариант 3: Блочные строки (<div> / <li>), внутри которых 2 или 3 дочерних элемента
    direct_children = [c for c in container.find_all(recursive=False) if c.get_text(strip=True)]
    for row in direct_children:
        cols = [c for c in row.find_all(recursive=False)]
        non_empty_cols = [c for c in cols if c.get_text(strip=True)]
        if len(non_empty_cols) == 2:
            add_pair(non_empty_cols[0].get_text(" ", strip=True), non_empty_cols[1].get_text(" ", strip=True))
        elif len(cols) == 3 and re.fullmatch(r'[.\s\-_:•]*', cols[1].get_text(strip=True)):
            add_pair(cols[0].get_text(" ", strip=True), cols[2].get_text(" ", strip=True))
    if params:
        return params

    # Вариант 4: Плоская CSS-сетка (только парные <div>Ключ</div><div>Значение</div>)
    if (
        container.name not in ('ul', 'ol')
        and 2 <= len(direct_children) <= 60
        and len(direct_children) % 2 == 0
        and all(c.name == 'div' for c in direct_children)
    ):
        pair_params = []
        valid_pairs = True
        for i in range(0, len(direct_children), 2):
            k = direct_children[i].get_text(" ", strip=True).rstrip(':').strip()
            v = direct_children[i + 1].get_text(" ", strip=True).strip()
            if not k or not v or ':' in k or len(k) > 80 or len(v) > 200:
                valid_pairs = False
                break
            pair_params.append((k, v))
        if valid_pairs and pair_params:
            for k, v in pair_params:
                add_pair(k, v)
            if params:
                return params

    # Вариант 5: Текстовые строки формата "Ключ: Значение" или "Ключ — Значение"
    for el in container.find_all(['li', 'p', 'div']):
        if el.find(['ul', 'ol', 'table', 'p', 'div']):
            continue
        direct_a = el.find('a', recursive=False)
        if direct_a and direct_a.get_text(strip=True) == el.get_text(strip=True):
            continue
        txt = el.get_text(" ", strip=True)
        if len(txt) > 220:
            continue
        if ':' in txt:
            k, v = txt.split(':', 1)
            if 2 <= len(k.strip()) <= 65 and 1 <= len(v.strip()) <= 160:
                add_pair(k, v)
        elif re.search(r'\s[—–-]\s', txt):
            k, v = re.split(r'\s[—–-]\s', txt, maxsplit=1)
            if 2 <= len(k.strip()) <= 65 and 1 <= len(v.strip()) <= 160:
                add_pair(k, v)
    if len(params) >= 2:
        return params
    params.clear()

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

def get_product_root(soup):
    main_el = soup.find('main')
    if main_el:
        return main_el
    body_el = soup.find('body')
    return body_el if body_el else soup

def is_pure_specs_text(text):
    t = text.strip().lower()
    if re.match(r'^(?:основні\s+|додаткові\s+|технічні\s+)?характеристики(?:\s+товару)?\s*:?', t):
        if re.search(r'(?:переваги|преимущества|опис\s+товару|описание\s+товара)', t):
            return False
        return True
    return False

def is_safe_desc_container(el):
    if not el or el.name in ('body', 'html', 'main', 'section'):
        return False
    if el.find('h1'):
        return False
    txt = el.get_text(" ", strip=True)
    if len(txt) < 40 or len(txt) > 15000:
        return False
    if '₴' in txt:
        return False
    if re.search(r'(?:купити|купить|в\s*кошик|в\s*корзину|швидке\s*замовлення)', txt, re.I):
        return False
    return True

def climb_to_desc_wrapper(node):
    curr = node if getattr(node, 'name', None) else node.parent
    best = None
    for _ in range(5):
        if not curr or curr.name in ('body', 'html', 'main'):
            break
        if is_safe_desc_container(curr):
            best = curr
        curr = curr.parent
    return best

def parse_product_details(session, url, product_name="", fallback_img="", debug_index=0):
    details = {
        "description": "",
        "params": [],
        "vendor_code": "",
        "brand": "",
        "images": [],
        "available": True,
        "category_path": []
    }
    if not url:
        if fallback_img:
            details["images"] = [fallback_img]
        return details

    try:
        res = fetch_page(session, url)
        if res.status_code != 200:
            if fallback_img:
                details["images"] = [fallback_img]
            return details

        soup = BeautifulSoup(res.text, 'html.parser')
        clean_prod_name = re.sub(r'\s+', ' ', product_name).strip().lower()

        # 0. Микроразметка JSON-LD (Schema.org Product)
        ld_product = {}
        for sc in soup.select('script[type="application/ld+json"]'):
            try:
                raw = sc.string or sc.get_text()
                if not raw:
                    continue
                parsed = json.loads(raw)
                objs = parsed if isinstance(parsed, list) else [parsed]
                for obj in objs:
                    if not isinstance(obj, dict):
                        continue
                    if obj.get('@type') == 'Product':
                        ld_product = obj
                    elif isinstance(obj.get('@graph'), list):
                        for g in obj['@graph']:
                            if isinstance(g, dict) and g.get('@type') == 'Product':
                                ld_product = g
            except Exception:
                pass

        if ld_product:
            details["vendor_code"] = str(ld_product.get('sku') or ld_product.get('mpn') or '').strip()
            brand_raw = ld_product.get('brand')
            if isinstance(brand_raw, dict):
                details["brand"] = str(brand_raw.get('name') or '').strip()
            elif isinstance(brand_raw, str):
                details["brand"] = brand_raw.strip()

            offers_ld = ld_product.get('offers')
            if isinstance(offers_ld, list) and offers_ld:
                avail_values = [str(o.get('availability') or '') for o in offers_ld if isinstance(o, dict)]
                if avail_values and not any('InStock' in a for a in avail_values):
                    details["available"] = False
            elif isinstance(offers_ld, dict):
                avail_str = str(offers_ld.get('availability') or '')
                if any(x in avail_str for x in ('OutOfStock', 'SoldOut', 'Discontinued')):
                    details["available"] = False

        # Рабочая копия контента страницы с удалением шапки, футера, меню и похожих товаров
        product_root = BeautifulSoup(str(get_product_root(soup)), 'html.parser')
        for junk in product_root.select(
            'header, nav, footer, aside, '
            '[class*="related"], [class*="similar"], [class*="viewed"], '
            '[class*="recommend"], [class*="cross-sell"], [class*="review"], [class*="comment"]'
        ):
            junk.decompose()

        # 1. Хлебные крошки (категория)
        bc_box = soup.select_one('nav[aria-label*="breadcrumb"], .breadcrumbs, .breadcrumb, [itemtype*="BreadcrumbList"], [class*="breadcrumb"]')
        if bc_box:
            h1_text = (soup.find('h1').get_text(" ", strip=True) if soup.find('h1') else "").lower()
            crumbs = []
            for el in bc_box.select('a, [itemprop="name"], li, span'):
                if el.find(['a', 'li']):
                    continue
                t = el.get_text(" ", strip=True)
                if not t or t in ('/', '>', '›', '»', '•'):
                    continue
                if t.lower() in ('головна', 'главная', 'каталог', 'магазин', h1_text):
                    continue
                if not crumbs or crumbs[-1] != t:
                    crumbs.append(t)
            details["category_path"] = crumbs

        # 2. Артикул / Код товара из HTML
        if not details["vendor_code"]:
            art_node = product_root.find(string=re.compile(r'(?:Артикул|Код\s*товару|Код)\s*:', re.I))
            if art_node and art_node.parent:
                parent_txt = art_node.parent.get_text(" ", strip=True)
                art_m = re.search(r'(?:Артикул|Код\s*товару|Код)\s*:\s*([^\s|,;]+)', parent_txt, re.I)
                if art_m:
                    details["vendor_code"] = art_m.group(1).strip()

        # 3. Наличие в HTML: если есть кнопка купить — товар доступен
        has_buy_btn = product_root.find(string=re.compile(r'(?:купити|купить|в\s*кошик|в\s*корзину)', re.I)) is not None
        if has_buy_btn:
            details["available"] = True
        else:
            root_lower = product_root.get_text(" ", strip=True).lower()
            if any(phrase in root_lower for phrase in ('немає в наявності', 'нет в наличии', 'товар закінчився', 'очікується надходження')):
                details["available"] = False

        # 4. Все фотографии товара (без дублей за именем самого файла)
        images = []
        seen_imgs = set()
        seen_filenames = set()

        def img_filename_key(norm_u):
            path_part = urlsplit(norm_u).path
            fname = path_part.rsplit('/', 1)[-1].lower()
            fname = re.sub(r'\s*\(\d+\)(?=\.[^.]+$)', '', fname)
            return fname

        def add_img(raw_u):
            norm = normalize_img_url(raw_u)
            if not norm or norm in seen_imgs:
                return
            fkey = img_filename_key(norm)
            if fkey and fkey in seen_filenames:
                return
            seen_imgs.add(norm)
            if fkey:
                seen_filenames.add(fkey)
            images.append(norm)

        if ld_product and ld_product.get('image'):
            ld_imgs = ld_product['image']
            if isinstance(ld_imgs, str):
                add_img(ld_imgs)
            elif isinstance(ld_imgs, list):
                for item_i in ld_imgs:
                    if isinstance(item_i, str):
                        add_img(item_i)
                    elif isinstance(item_i, dict):
                        add_img(item_i.get('url') or item_i.get('contentUrl') or '')

        for a in product_root.select('a[href]'):
            href = a.get('href', '').strip()
            if re.search(r'\.(?:jpe?g|png|webp)(?:\?.*)?$', href, re.I) or a.has_attr('data-fancybox') or a.has_attr('data-gallery'):
                add_img(href)

        gallery_imgs = product_root.select(
            '[class*="gallery"] img, [class*="slider"] img, [class*="swiper"] img, '
            '[class*="photo"] img, [class*="image"] img, [class*="thumb"] img, [itemprop="image"]'
        )
        if not gallery_imgs:
            gallery_imgs = product_root.select('img')

        for img in gallery_imgs:
            for attr in ('data-zoom-image', 'data-large', 'data-full', 'data-origin', 'data-src', 'data-lazy-src', 'src'):
                val = img.get(attr)
                if val:
                    add_img(val)
                    break

        if not images and fallback_img:
            images.append(fallback_img)
        details["images"] = images

        # 5. Характеристики
        merged_params = []
        seen_param_keys = set()
        spec_boxes = []

        def merge_specs(pairs, box=None):
            if not pairs:
                return
            if box is not None:
                spec_boxes.append(box)
            for k, v in pairs:
                if k.lower() not in seen_param_keys:
                    seen_param_keys.add(k.lower())
                    merged_params.append((k, v))

        for text_node in product_root.find_all(string=re.compile(r'^\s*(?:основні\s+|додаткові\s+|технічні\s+)?характеристики(?:\s+товару)?\s*:?\s*$', re.I)):
            heading_el = text_node.parent
            if not heading_el or heading_el.name in ('script', 'style', 'title'):
                continue

            candidates = []
            tab_trigger = heading_el if heading_el.name in ('a', 'button') else heading_el.find_parent(['a', 'button', 'li'])
            if tab_trigger:
                href_target = (tab_trigger.get('href') or '').strip()
                if href_target.startswith('#') and len(href_target) > 1:
                    target_el = product_root.select_one(href_target)
                    if target_el:
                        candidates.append(target_el)
                for attr_name in ('data-tab', 'data-target', 'aria-controls'):
                    t_val = (tab_trigger.get(attr_name) or '').strip().lstrip('#')
                    if t_val:
                        target_el = product_root.find(id=t_val) or product_root.select_one(f'[data-tab-content="{t_val}"]')
                        if target_el:
                            candidates.append(target_el)

            if heading_el.name in ('span', 'strong', 'b', 'em') and not heading_el.find_next_sibling():
                heading_el = heading_el.parent

            if heading_el:
                if heading_el.find_next_sibling():
                    candidates.append(heading_el.find_next_sibling())
                if heading_el.parent and heading_el.parent.find_next_sibling():
                    candidates.append(heading_el.parent.find_next_sibling())

            for cand in candidates:
                extracted = extract_specs_from_container(cand)
                if extracted:
                    merge_specs(extracted, cand)

        for cand in product_root.select(
            '[class*="feature"], [class*="spec"], [class*="char"], '
            '[class*="param"], [class*="attr"], [class*="prop"], table'
        ):
            extracted = extract_specs_from_container(cand)
            if len(extracted) >= 2:
                merge_specs(extracted, cand)

        details["params"] = merged_params

        # 6. Описание товара
        desc_candidates = []

        for marker_node in product_root.find_all(string=re.compile(r'(?:переваги|преимущества|комплектація|комплектация|особливості|особенности)\s*:?', re.I)):
            if marker_node.parent and marker_node.parent.name in ('script', 'style', 'title'):
                continue
            wrapper = climb_to_desc_wrapper(marker_node)
            if wrapper and wrapper not in desc_candidates:
                desc_candidates.append(wrapper)

        for text_node in product_root.find_all(string=re.compile(r'^\s*опис(?:\s+товару)?\s*:?\s*$', re.I)):
            h_el = text_node.parent
            if not h_el or h_el.name in ('script', 'style', 'title'):
                continue
            tab_tr = h_el if h_el.name in ('a', 'button') else h_el.find_parent(['a', 'button', 'li'])
            if tab_tr:
                href_t = (tab_tr.get('href') or '').strip()
                if href_t.startswith('#') and len(href_t) > 1:
                    t_el = product_root.select_one(href_t)
                    if t_el:
                        desc_candidates.append(t_el)
                for attr_name in ('data-tab', 'data-target', 'aria-controls'):
                    t_val = (tab_tr.get(attr_name) or '').strip().lstrip('#')
                    if t_val:
                        t_el = product_root.find(id=t_val) or product_root.select_one(f'[data-tab-content="{t_val}"]')
                        if t_el:
                            desc_candidates.append(t_el)
            if h_el.name in ('span', 'strong', 'b', 'em') and not h_el.find_next_sibling():
                h_el = h_el.parent
            if h_el and h_el.find_next_sibling():
                desc_candidates.append(h_el.find_next_sibling())
            if h_el and h_el.parent and h_el.parent.find_next_sibling():
                desc_candidates.append(h_el.parent.find_next_sibling())

        desc_candidates.extend(product_root.select(
            '[itemprop="description"], .product-description, .product__description, '
            '.product-about__description, .product-info__description, '
            '.user-content, .ck-content, .editor-content, .text-editor, '
            '.product-text, .product__text, [class*="product-desc"], [class*="product__desc"], '
            '#description, [data-tab="description"], [data-tab-content="description"]'
        ))

        for sb in spec_boxes:
            wrapper = climb_to_desc_wrapper(sb)
            if wrapper and wrapper not in desc_candidates:
                desc_candidates.append(wrapper)

        for cand in desc_candidates:
            if not cand or cand in spec_boxes:
                continue
            cand_text = cand.get_text(" ", strip=True)
            if len(cand_text) < 40:
                continue
            if cand_text.lower() == clean_prod_name:
                continue
            if is_pure_specs_text(cand_text):
                continue
            formatted = format_clean_description(cand)
            if len(formatted) >= 40 and formatted.lower() != clean_prod_name and not is_pure_specs_text(formatted):
                details["description"] = formatted
                break

        if not details["description"] and ld_product and ld_product.get('description'):
            ld_desc = format_clean_description(BeautifulSoup(str(ld_product['description']), 'html.parser'))
            if len(ld_desc) >= 40 and ld_desc.lower() != clean_prod_name and not is_pure_specs_text(ld_desc):
                details["description"] = ld_desc

        if debug_index and (not details["description"] or len(details["params"]) < 2):
            dbg_file = f"debug_product_{debug_index}.html"
            dbg_soup = BeautifulSoup(str(product_root), 'html.parser')
            for g in dbg_soup.select('script:not([type="application/ld+json"]), style, svg, iframe, noscript'):
                g.decompose()
            clean_dump = re.sub(r'\s+', ' ', str(dbg_soup))
            with open(dbg_file, "w", encoding="utf-8") as df:
                df.write(clean_dump)
            print(f"      🛠️ Сохранен дамп карточки ({len(clean_dump)} симв.): {dbg_file}")

    except Exception as e:
        print(f"      ⚠️ Не удалось спарсить детали {url}: {e}")
        if not details["images"] and fallback_img:
            details["images"] = [fallback_img]

    return details


def load_existing_feed(filename=FEED_FILE):
    """Загружает ранее сохранённый feed.xml, чтобы не перепарсивать карточки старых товаров."""
    categories_map = {}
    existing_offers = {}

    if not os.path.exists(filename) or os.path.getsize(filename) == 0:
        return categories_map, existing_offers

    try:
        tree = ET.parse(filename)
        root = tree.getroot()

        for cat_el in root.findall('.//categories/category'):
            c_id_str = (cat_el.get('id') or '').strip()
            c_name = (cat_el.text or '').strip()
            p_id_str = (cat_el.get('parentId') or '').strip()
            if c_id_str.isdigit() and c_name:
                c_id = int(c_id_str)
                p_id = int(p_id_str) if p_id_str.isdigit() else None
                categories_map[(c_name, p_id)] = c_id

        for offer_el in root.findall('.//offers/offer'):
            prod_id = (offer_el.get('id') or '').strip()
            if not prod_id:
                continue

            name_val = (offer_el.findtext('name') or '').strip()
            url_val = (offer_el.findtext('url') or '').strip()
            if is_excluded_item(name_val, url_val):
                continue

            pics = [p.text.strip() for p in offer_el.findall('picture') if p.text and p.text.strip()]
            params = []
            for p_el in offer_el.findall('param'):
                p_name = (p_el.get('name') or '').strip()
                p_val = (p_el.text or '').strip()
                if p_name and p_val:
                    params.append((p_name, p_val))

            existing_offers[prod_id] = {
                "id": prod_id,
                "available": (offer_el.get('available') or 'true').strip(),
                "url": url_val,
                "price": (offer_el.findtext('price') or '0').strip(),
                "currencyId": (offer_el.findtext('currencyId') or 'UAH').strip(),
                "categoryId": (offer_el.findtext('categoryId') or '').strip(),
                "pictures": pics,
                "name": name_val,
                "vendor": (offer_el.findtext('vendor') or '').strip(),
                "vendorCode": (offer_el.findtext('vendorCode') or '').strip(),
                "description": (offer_el.findtext('description') or '').strip(),
                "params": params,
            }

        print(f"📂 Загружен текущий {filename}: {len(existing_offers)} товаров, {len(categories_map)} категорий.")
    except Exception as e:
        print(f"⚠️ Не удалось прочитать текущий {filename} ({e}) — запускаем полный парсинг.")
        return {}, {}

    return categories_map, existing_offers


def render_offer_xml(offer):
    cat_xml = f"\n            <categoryId>{html.escape(str(offer['categoryId']))}</categoryId>" if offer.get("categoryId") else ""
    pictures_xml = "".join(f"\n            <picture>{html.escape(u)}</picture>" for u in offer.get("pictures", []))
    vendor_xml = f"\n            <vendor>{html.escape(offer['vendor'])}</vendor>" if offer.get("vendor") else ""
    code_xml = f"\n            <vendorCode>{html.escape(offer['vendorCode'])}</vendorCode>" if offer.get("vendorCode") else ""
    desc_xml = f"\n            <description>{html.escape(offer['description'])}</description>" if offer.get("description") else ""
    params_xml = ""
    for p_name, p_val in offer.get("params", []):
        params_xml += f'\n            <param name="{html.escape(p_name)}">{html.escape(p_val)}</param>'

    return f"""
        <offer id="{html.escape(str(offer['id']))}" available="{html.escape(str(offer['available']))}">
            <url>{html.escape(offer['url'])}</url>
            <price>{html.escape(str(offer['price']))}</price>
            <currencyId>{html.escape(offer.get('currencyId', 'UAH'))}</currencyId>{cat_xml}{pictures_xml}
            <name>{html.escape(offer['name'])}</name>{vendor_xml}{code_xml}{desc_xml}{params_xml}
        </offer>"""


def save_xml_feed(categories_map, offers_dict, filename=FEED_FILE):
    categories_xml = ""
    if categories_map:
        cat_lines = ["\n        <categories>"]
        for (c_name, p_id), c_id in sorted(categories_map.items(), key=lambda x: x[1]):
            p_attr = f' parentId="{p_id}"' if p_id else ""
            cat_lines.append(f'            <category id="{c_id}"{p_attr}>{html.escape(c_name)}</category>')
        cat_lines.append("        </categories>")
        categories_xml = "\n".join(cat_lines)

    offers_xml = "".join(render_offer_xml(offer) for offer in offers_dict.values())

    current_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    final_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<yml_catalog date="{current_time}">
    <shop>
        <name>100GRN</name>
        <company>100GRN</company>
        <url>https://100grn.com.ua/</url>
        <currencies>
            <currency id="UAH" rate="1"/>
        </currencies>{categories_xml}
        <offers>{offers_xml}
        </offers>
    </shop>
</yml_catalog>
"""
    with open(filename, "w", encoding="utf-8") as f:
        f.write(final_xml)


session = requests.Session()
session.headers.update(HEADERS)

if TEST_LIMIT or FULL_REFRESH:
    categories_map, existing_offers = {}, {}
else:
    categories_map, existing_offers = load_existing_feed(FEED_FILE)

offers_store = dict(existing_offers)
seen_ids = set()

new_details_parsed = 0
fast_updated_count = 0
deactivated_count = 0
total_skipped = 0
last_saved_seen = 0
crawl_completed_cleanly = False
current_url = BASE_URL

if TEST_LIMIT:
    mode_label = f"ТЕСТОВЫЙ РЕЖИМ (лимит: {TEST_LIMIT} шт.)"
elif FULL_REFRESH or not existing_offers:
    mode_label = f"ПОЛНЫЙ ПАРСИНГ КАРТОЧЕК (макс. страниц: {MAX_PAGES})"
else:
    mode_label = f"БЫСТРЫЙ ИНКРЕМЕНТАЛЬНЫЙ РЕЖИМ (в базе: {len(existing_offers)} товаров)"

print(f"🚀 Старт 100grn.com.ua — {mode_label}...")

try:
    for page in range(1, MAX_PAGES + 1):
        if not current_url or (TEST_LIMIT and len(seen_ids) >= TEST_LIMIT):
            crawl_completed_cleanly = True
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
                crawl_completed_cleanly = True
                break

            page_new = 0
            page_fast = 0

            for idx, item in enumerate(items):
                if TEST_LIMIT and len(seen_ids) >= TEST_LIMIT:
                    break

                # 1. Превью-фото из каталога (резервное)
                img_src = ""
                img_alt = ""
                for img in item.select('img'):
                    src = (
                        img.get('data-src') or
                        img.get('data-lazy-src') or
                        img.get('src') or ""
                    ).strip()
                    norm = normalize_img_url(src)
                    if not norm:
                        continue
                    img_src = norm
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

                # Фильтр: отсекаем одежду и обувь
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

                # 4. Цена и наличие с карточки каталога
                price_elem = item.select_one('.catalogCard-price, .catalog-grid__price, [class*="price"], [class*="cost"]')
                price_text = price_elem.get_text(" ", strip=True) if price_elem else item.get_text(" ", strip=True)
                price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)\s*₴', price_text)
                if not price_match and price_elem:
                    price_match = re.search(r'(\d[\d\s]*(?:[.,]\d+)?)', price_text)
                price = re.sub(r'\s+', '', price_match.group(1)).replace(',', '.') if price_match else "0"

                if not prod_id or prod_id in seen_ids or price == "0" or not name:
                    continue

                card_available = detect_card_availability(item, fallback=True)
                seen_ids.add(prod_id)

                # Если товар уже есть в feed.xml с картинками — обновляем только цену и наличие без захода внутрь
                existing = existing_offers.get(prod_id)
                if existing and existing.get("pictures") and not FULL_REFRESH and not TEST_LIMIT:
                    updated_offer = dict(existing)
                    updated_offer["price"] = price
                    updated_offer["available"] = "true" if card_available else "false"
                    updated_offer["name"] = name
                    if link:
                        updated_offer["url"] = link
                    offers_store[prod_id] = updated_offer
                    fast_updated_count += 1
                    page_fast += 1
                    continue

                # 5. Новый товар (или без фото / полный проход) — заходим на страницу товара
                dbg_idx = (len(seen_ids)) if TEST_LIMIT else 0
                details = parse_product_details(
                    session, link, product_name=name, fallback_img=img_src, debug_index=dbg_idx
                )
                time.sleep(0.3)

                description = details["description"]
                params = details["params"]
                vendor_code = details["vendor_code"]
                brand = details["brand"]
                images = details["images"]
                final_available = card_available and details["available"]
                available_str = "true" if final_available else "false"

                # Регистрация категории из хлебных крошек
                cat_id_str = ""
                if details["category_path"]:
                    parent_cat_id = None
                    for c_name in details["category_path"]:
                        c_key = (c_name, parent_cat_id)
                        if c_key not in categories_map:
                            categories_map[c_key] = max(categories_map.values(), default=0) + 1
                        parent_cat_id = categories_map[c_key]
                    if parent_cat_id:
                        cat_id_str = str(parent_cat_id)

                if TEST_LIMIT or (idx == 0 and page in (1, 2)):
                    print(
                        f"   🔎 Новый товар #{len(seen_ids)}: id='{prod_id}' | арт='{vendor_code}' | "
                        f"фото={len(images)} шт. | опис={len(description)} симв. | хар-к={len(params)} | avail={available_str}"
                    )

                offers_store[prod_id] = {
                    "id": prod_id,
                    "available": available_str,
                    "url": link,
                    "price": price,
                    "currencyId": "UAH",
                    "categoryId": cat_id_str,
                    "pictures": images,
                    "name": name,
                    "vendor": brand,
                    "vendorCode": vendor_code,
                    "description": description,
                    "params": params,
                }
                new_details_parsed += 1
                page_new += 1

            print(
                f"   📦 Стр. {page}: обновлено быстро={page_fast}, новых спарсено={page_new} "
                f"(Всего в проходе: {len(seen_ids)} | Отсеяно: {total_skipped})"
            )

            if (not TEST_LIMIT and SAVE_EVERY_PAGES and page % SAVE_EVERY_PAGES == 0 and len(seen_ids) > last_saved_seen):
                save_xml_feed(categories_map, offers_store, FEED_FILE)
                last_saved_seen = len(seen_ids)
                print(f"   💾 Промежуточное сохранение {FEED_FILE} ({len(offers_store)} товаров)")

            if TEST_LIMIT and len(seen_ids) >= TEST_LIMIT:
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
            else:
                crawl_completed_cleanly = True

        except Exception as e:
            print(f"   ❌ Ошибка на странице {page}: {e}")
            break

    # Если каталог пройден до конца без сбоев — товарам, которых больше нет на сайте, ставим available="false"
    if crawl_completed_cleanly and not TEST_LIMIT:
        for pid, offer in offers_store.items():
            if pid not in seen_ids and offer.get("available") != "false":
                offer["available"] = "false"
                deactivated_count += 1

finally:
    save_xml_feed(categories_map, offers_store, FEED_FILE)

print(
    f"\n🎉 Готово! Всего в {FEED_FILE}: {len(offers_store)} | "
    f"Новых спарсено: {new_details_parsed} | "
    f"Быстро обновлено: {fast_updated_count} | "
    f"Снято с наличия (пропали с сайта): {deactivated_count} | "
    f"Отсеяно (одежда/обувь): {total_skipped}"
)

if TEST_LIMIT:
    print("\n--- РЕЗУЛЬТАТ ТЕСТОВОГО XML ---")
    print("".join(render_offer_xml(o) for o in offers_store.values()))
