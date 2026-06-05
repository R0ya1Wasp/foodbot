# VK бот для поиска рецептов по ингредиенту

## Установка
```bash
pip install -r requirements.txt
```
## Запуск
```bash
python vk_bot.py
```
## Как пользоваться
1. Напиши боту в личные сообщения группы
2. Напиши ингредиент на русском: курица, яйцо, картошка, помидор
3. Бот найдёт по 1 рецепту с каждого из 3 сайтов
## Структура

```
├── vk_bot.py              # Основной бот (Long Poll)
├── config.py              # Токены, прокси, перевод ингредиентов
├── database.py            # SQLite база пользователей
├── parsers/
│   ├── __init__.py
│   ├── themealdb_parser.py   
│   ├── iamcook_parser.py     
│   └── spoonacular_parser.py  
└── requirements.txt
```