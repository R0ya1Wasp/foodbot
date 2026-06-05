import aiohttp
from typing import List, Dict
from urllib.parse import quote
from config import PARSER_PROXY

# API ключ Spoonacular (бесплатный тариф, 150 запросов/день)
SPOONACULAR_API_KEY = "176845b98b45438b9b6864f98254393f"

BASE_URL = "https://api.spoonacular.com/recipes"

async def parse_spoonacular(ingredient: str, offset: int = 0) -> List[Dict]:
    """Поиск рецептов через Spoonacular API (бесплатно, 150 запросов/день).

    offset — сдвиг для получения разных рецептов при повторных запросах.
    """
    results = []

    if not SPOONACULAR_API_KEY or SPOONACULAR_API_KEY == "":
        print("Spoonacular: API ключ не указан! Получи бесплатный ключ на https://spoonacular.com/food-api/console#Dashboard")
        return results

    # Ищем рецепты по ингредиенту
    url = f"{BASE_URL}/complexSearch?query={quote(ingredient)}&number=10&offset={offset}&apiKey={SPOONACULAR_API_KEY}"
    print(f"Spoonacular URL: {url[:80]}...")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, proxy=PARSER_PROXY, timeout=30, ssl=False) as response:
                print(f"Spoonacular статус: {response.status}")
                if response.status != 200:
                    text = await response.text()
                    print(f"Spoonacular ошибка: {text[:200]}")
                    return results

                data = await response.json()
                recipes = data.get("results", [])
                print(f"Spoonacular найдено: {len(recipes)}")

                if not recipes:
                    return results

                # Берём первый рецепт
                recipe = recipes[0]
                recipe_id = recipe.get("id", "")
                title = recipe.get("title", "Без названия")

                # Получаем детали рецепта
                detail_url = f"{BASE_URL}/{recipe_id}/information?apiKey={SPOONACULAR_API_KEY}"
                async with session.get(detail_url, proxy=PARSER_PROXY, timeout=30, ssl=False) as detail_resp:
                    if detail_resp.status == 200:
                        detail = await detail_resp.json()

                        # Ингредиенты
                        ingredients_list = []
                        for ing in detail.get("extendedIngredients", []):
                            ingredients_list.append(ing.get("original", ""))
                        ingredients_text = ", ".join(ingredients_list[:8])

                        # Инструкции
                        instructions = ""
                        analyzed = detail.get("analyzedInstructions", [])
                        if analyzed and analyzed[0].get("steps"):
                            steps = analyzed[0]["steps"]
                            instructions = " ".join([s["step"] for s in steps[:3]])
                            if instructions:
                                instructions = instructions[:200] + "..."

                        # Ссылка на источник
                        source_url = detail.get("sourceUrl", "")
                        if not source_url:
                            source_url = f"https://spoonacular.com/recipes/{title.replace(' ', '-').lower()}-{recipe_id}"

                        results.append({
                            "site": "Spoonacular",
                            "title": title,
                            "link": source_url,
                            "ingredients": ingredients_text,
                            "instructions": instructions,
                            "thumb": detail.get("image", "")
                        })
                        print(f"Spoonacular ВЗЯЛ: {title}")
                    else:
                        # Если не получили детали — возвращаем базовую инфу
                        results.append({
                            "site": "Spoonacular",
                            "title": title,
                            "link": f"https://spoonacular.com/recipes/{title.replace(' ', '-').lower()}-{recipe_id}",
                            "ingredients": "",
                            "instructions": "",
                            "thumb": recipe.get("image", "")
                        })
                        print(f"Spoonacular ВЗЯЛ (без деталей): {title}")

    except Exception as e:
        print(f"Spoonacular ОШИБКА: {e}")
        import traceback
        traceback.print_exc()

    print(f"Spoonacular результатов: {len(results)}")
    return results
