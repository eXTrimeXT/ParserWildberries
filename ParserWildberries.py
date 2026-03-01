import requests
import logging
import urllib.parse
import time
import json
import pandas as pd
from uuid import uuid4
from typing import Optional, List, Dict
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("wb_parser.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class ParserWildberries:
    def __init__(self, query: str = "пальто из натуральной шерсти", output_dir: str = "output"):
        self.query = query
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        self.base_url = "https://www.wildberries.ru/__internal/u-search/exactmatch/ru/common/v18/search"
        self.device_id = f"site_{uuid4().hex}"
        self.session = requests.Session()
        
        self.params = {
            "ab_testing": "false",
            "appType": "1",
            "curr": "rub",
            "dest": "-1255987",
            "hide_vflags": "4294967296",
            "inheritFilters": "false",
            "lang": "ru",
            "query": query,
            "resultset": "catalog",
            "sort": "popular",
            "spp": "30",
            "suppressSpellcheck": "false",
        }

        query_encoded = urllib.parse.quote(query, safe='')
        
        self.headers = {
            "accept": "*/*",
            "accept-language": "ru-RU,ru;q=0.9",
            "content-type": "application/json",
            "deviceid": self.device_id,
            "dnt": "1",
            "referer": f"https://www.wildberries.ru/catalog/0/search.aspx?search={query_encoded}",
            "sec-ch-ua": '"Not:A-Brand";v="99", "Google Chrome";v="145", "Chromium";v="145"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Linux"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
            "x-device-id": self.device_id,
            "x-device-platform": "Web",
            "x-queryid": f"qid{uuid4().hex[:20]}{time.strftime('%Y%m%d%H%M%S')}",
            "x-requested-with": "XMLHttpRequest",
            "x-spa-version": "13.24.13",
            "x-userid": "0",
        }

        self.cookies = {
            "x_wbaas_token": "1.1000.cd8b8df85c8249ac90c9a1d32844ef40.MHwzNy4xMTIuMTM2LjE0MHxNb3ppbGxhLzUuMCAoWDExOyBMaW51eCB4ODZfNjQpIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xNDUuMC4wLjAgU2FmYXJpLzUzNy4zNnwxNzczNTYwOTIzfHJldXNhYmxlfDJ8ZXlKb1lYTm9Jam9pSW4wPXwwfDN8MTc3Mjk1NjEyM3wx.MEYCIQC1VMtKCZi72hCj1yAfB9vicguByYfUHolTnwpK5nzbvgIhAO4O/oYbPvH0D6a8VNxgJo1g0mQTGBUw52ofr6ml97rm",
            "_wbauid": "6432347581772351480",
            "_cp": "1",
        }

        self._cdn_cache: Dict[int, dict] = {}

    def get_products(self, page: int = 1) -> Optional[List[Dict]]:
        """Получает список товаров по поисковому запросу"""
        try:
            self.params["page"] = page
            response = self.session.get(
                self.base_url,
                params=self.params,
                headers=self.headers,
                cookies=self.cookies,
                timeout=15
            )
            
            if not response.text.strip().startswith("{"):
                logger.error(f"Не JSON ответ: {response.text[:150]}")
                return None
                
            data = response.json()
            return data.get("products", [])
            
        except Exception as e:
            logger.error(f"Ошибка запроса: {e}")
            return None

    def _build_cdn_url(self, product_id: int, endpoint: str = "card.json") -> str:
        """Генерирует CDN-URL для товара"""
        pid_str = str(product_id).zfill(9)
        vol, part = pid_str[:4], pid_str[:6]
        return f"https://rst-basket-cdn-08.geobasket.ru/vol{vol}/part{part}/{product_id}/info/ru/{endpoint}"

    def _build_image_url(self, product_id: int, img_num: int) -> str:
        """Генерирует URL изображения товара"""
        pid_str = str(product_id).zfill(9)
        vol, part = pid_str[:4], pid_str[:6]
        return f"https://basket-16.wbbasket.ru/vol{vol}/part{part}/{product_id}/images/big/{img_num}.webp"

    def get_product_images(self, product_id: int) -> List[str]:
        """Получает список URL изображений товара, перебор по номерам"""
        headers = {
            "accept": "*/*",
            "referer": f"https://www.wildberries.ru/catalog/{product_id}/detail.aspx",
            "user-agent": self.headers["user-agent"],
        }
        
        images = []
        for img_num in range(1, 51):  # макс. 50 изображений
            img_url = self._build_image_url(product_id, img_num)
            try:
                response = self.session.head(img_url, headers=headers, timeout=3)
                if response.status_code == 200:
                    images.append(img_url)
                else:
                    break  # 404 — закончились изображения
            except:
                break
            time.sleep(0.05)
        
        return images

    def get_product_details(self, product_id: int) -> Dict:
        """Получает детали товара: описание, характеристики, изображения"""
        if product_id in self._cdn_cache:
            return self._cdn_cache[product_id]
        
        headers = {
            "accept": "*/*",
            "referer": f"https://www.wildberries.ru/catalog/{product_id}/detail.aspx",
            "user-agent": self.headers["user-agent"],
        }
        
        result = {"images": [], "description": "", "characteristics": {}}
        
        # Получаем card.json
        try:
            url = self._build_cdn_url(product_id, "card.json")
            response = self.session.get(url, headers=headers, timeout=10)
            if response.status_code == 200 and response.text.strip().startswith("{"):
                data = response.json()
                result["description"] = data.get("description", "").replace("\n", " ")
                result["characteristics"] = data.get("grouped_options", {})
        except Exception as e:
            logger.debug(f"Ошибка card.json: {e}")
        
        # Получаем изображения
        result["images"] = self.get_product_images(product_id)
        
        self._cdn_cache[product_id] = result
        return result

    def _extract_country(self, characteristics: list) -> str:
        """Извлекает страну производства из структуры характеристик"""
        if not characteristics:
            return ""
        
        for group in characteristics:
            for option in group.get("options", []):
                if option.get("name") == "Страна производства":
                    return option.get("value", "").strip()
        return ""

    def save_to_excel(self, products: List[Dict], filename: str = "table.xlsx"):
        """Сохраняет товары в XLSX + фильтрованную выборку"""
        filepath = self.output_dir / filename
        
        rows = []
        for idx, product in enumerate(products):
            product_id = product.get("id")
            if not product_id:
                continue
            
            details = self.get_product_details(product_id)
            price_raw = product.get("sizes", [{}])[0].get("price", {}).get("product", 0)
            price = price_raw / 100 if price_raw else 0

            # print(f"{details.get('characteristics')["options"]=}")

            rows.append({
                "url": f"https://www.wildberries.ru/catalog/{product_id}/detail.aspx",
                "article": product.get("id", ""),
                "name": product.get("name", ""),
                "price": round(price, 2),
                "description": details.get("description", ""),
                "images": ", ".join(details.get("images", [])),
                "characteristics": json.dumps(details.get("characteristics", {}), ensure_ascii=False),
                "seller_name": product.get("supplier", ""),
                "seller_url": f"https://www.wildberries.ru/seller/{product.get('supplierId')}" if product.get("supplierId") else "",
                "sizes": ", ".join([s.get("name") for s in product.get("sizes", []) if s.get("name")]),
                "rating": product.get("reviewRating", 0),
                "reviews_count": product.get("nmFeedbacks", 0),
                "country": self._extract_country(details.get("characteristics", []))
            })
            
            if (idx + 1) % 10 == 0:
                logger.info(f"Обработано {idx + 1}/{len(products)} товаров...")
            time.sleep(0.3)
        
        if not rows:
            logger.warning("Нет данных для сохранения")
            return
        
        # Полный каталог
        df = pd.DataFrame(rows)
        df.to_excel(filepath, index=False, engine="openpyxl")
        logger.info(f"Сохранено {len(df)} товаров в {filepath}")
        
        # Фильтрованная выборка: рейтинг ≥4.5, цена ≤10000
        filtered = df[(df["rating"] >= 4.5) & (df["price"] <= 10000) & (df["country"] == "Россия")]
        filtered_path = str(filepath).replace(".xlsx", "_filtered.xlsx")
        filtered.to_excel(filtered_path, index=False, engine="openpyxl")
        logger.info(f"Выборка: {len(filtered)} товаров в {filtered_path}")


def main():
    print("Wildberries Parser — запуск")

    QUERY = "пальто из натуральной шерсти"
    MAX_PAGES = 1
    DETAIL_LIMIT = 2
    
    parser = ParserWildberries(query=QUERY, output_dir="wb_output")
    
    # Сбор товаров из поиска
    all_products = []
    for page in range(1, MAX_PAGES + 1):
        logger.info(f"Страница {page}/{MAX_PAGES}")
        products = parser.get_products(page=page)
        if not products:
            break
        all_products.extend(products)
        if len(products) < 100:
            break
        time.sleep(2.0)
    
    if not all_products:
        print("Не удалось получить товары")
        return
    
    # Экспорт в Excel
    print(f"\nЭкспорт в XLSX...")
    parser.save_to_excel(all_products[:DETAIL_LIMIT])    
    print(f"\nГотово! Файлы в: {parser.output_dir.absolute()}")


if __name__ == "__main__":
    main()