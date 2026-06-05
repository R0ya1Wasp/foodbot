import aiohttp
import random
from typing import List, Dict
from config import PARSER_PROXY, INGREDIENT_EN_TO_RU

BASE_URL = "https://www.themealdb.com/api/json/v1/1"

def translate_ingredients(ingredients_text: str) -> str:
    if not ingredients_text:
        return ingredients_text
    words = ingredients_text.split(", ")
    translated = []
    for word in words:
        word_clean = word.strip().lower()
        if word_clean in INGREDIENT_EN_TO_RU:
            translated.append(INGREDIENT_EN_TO_RU[word_clean])
        else:
            found = False
            for en, ru in INGREDIENT_EN_TO_RU.items():
                if en in word_clean or word_clean in en:
                    translated.append(ru)
                    found = True
                    break
            if not found:
                translated.append(word)
    return ", ".join(translated)

async def parse_themealdb(ingredient: str, offset: int = 0) -> List[Dict]:
    """Поиск рецептов через TheMealDB API.

    offset — используется как seed для рандома (TheMealDB не поддерживает offset).
    """
    results = []
    url = f"{BASE_URL}/filter.php?i={ingredient}"
    print(f"TheMealDB URL: {url}")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, proxy=PARSER_PROXY, timeout=30, ssl=False) as response:
                print(f"TheMealDB статус: {response.status}")
                if response.status != 200:
                    print(f"TheMealDB: статус не 200")
                    return results

                data = await response.json()
                meals = data.get("meals", []) or []
                print(f"TheMealDB найдено блюд: {len(meals)}")

                if not meals:
                    print("TheMealDB: пустой ответ (meals is None или пустой)")
                    return results

                # РАНДОМНЫЙ выбор с seed на основе offset — чтобы при повторных запросах
                # был разный результат, но детерминированный для одного offset
                random.seed(offset)
                idx = random.randint(0, len(meals) - 1)
                random.seed()  # Сбрасываем seed

                meal = meals[idx]
                meal_id = meal.get("idMeal", "")
                title = meal.get("strMeal", "Без названия")
                print(f"TheMealDB выбрано [{idx}]: {title} (id={meal_id})")

                detail_url = f"{BASE_URL}/lookup.php?i={meal_id}"
                print(f"TheMealDB detail URL: {detail_url}")

                async with session.get(detail_url, proxy=PARSER_PROXY, timeout=30, ssl=False) as detail_resp:
                    print(f"TheMealDB detail статус: {detail_resp.status}")
                    if detail_resp.status == 200:
                        detail_data = await detail_resp.json()
                        detail_meals = detail_data.get("meals", []) or []
                        print(f"TheMealDB detail meals: {len(detail_meals)}")

                        if detail_meals:
                            detail = detail_meals[0]
                            instructions = detail.get("strInstructions", "")
                            if instructions:
                                instructions = instructions[:200] + "..."
                            ingredients_list = []
                            for i in range(1, 21):
                                ing = detail.get(f"strIngredient{i}")
                                measure = detail.get(f"strMeasure{i}")
                                if ing and ing.strip():
                                    ing_text = f"{measure.strip() if measure else ''} {ing.strip()}".strip()
                                    ingredients_list.append(ing_text)
                            ingredients_text = ", ".join(ingredients_list[:8])
                            ingredients_ru = translate_ingredients(ingredients_text)
                            results.append({
                                "site": "TheMealDB",
                                "title": title,
                                "link": f"https://www.themealdb.com/meal/{meal_id}",
                                "ingredients": ingredients_ru,
                                "instructions": instructions,
                                "thumb": ""
                            })
                            print(f"TheMealDB УСПЕХ: {title}")
    except Exception as e:
        print(f"TheMealDB ОШИБКА: {e}")
        import traceback
        traceback.print_exc()

    print(f"TheMealDB результатов: {len(results)}")
    return results
