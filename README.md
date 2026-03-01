# Wildberries Parser

Парсер каталога Wildberries для сбора данных о товарах и экспорта в XLSX.

## Возможности

* Поиск товаров по ключевому запросу
* Сбор данных: ссылка, артикул, название, цена, описание, изображения, характеристики, селлер, размеры, рейтинг, отзывы, страна производства
* Экспорт в два файла: полный каталог и выборка с фильтром (рейтинг от 4.5, цена до 10000, Россия)

## Установка

```bash
git clone 
cd wildberries_parser
python -m venv .venv
# Linux
source .venv/bin/activate
# Windows
.\.venv\bin\activate.ps1
pip install -r requirements.txt
python ParserWildberries.py
```

## Настройка

Измените параметры в функции `main()`:

* `QUERY` — поисковый запрос
* `MAX_PAGES` — количество страниц для парсинга
* `DETAIL_LIMIT` — число товаров для детального сбора
* `output_dir` — папка для сохранения результатов

## Структура выходных данных

Файл `table.xlsx` содержит столбцы: url, article, name, price, description, images, characteristics, seller_name, seller_url, sizes, rating, reviews_count, country.

Файл `table_filtered.xlsx` содержит отфильтрованные товары по критериям: рейтинг ≥ 4.5, цена ≤ 10000, страна производства Россия.

## Примечание

Используйте в образовательных целях. При частых запросах возможна блокировка. Соблюдайте условия использования Wildberries.