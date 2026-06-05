import aiohttp
from bs4 import BeautifulSoup
from typing import List, Dict
from urllib.parse import quote
from config import PARSER_PROXY

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Referer": "https://menunedeli.ru/",
}

BAD_WORDS = {
    "рецепты", "главная", "поиск", "menunedeli", "кухня", "меню", "автор",
    "категории", "теги", "о нас", "контакты", "войти", "регистрация",
    "форум", "статьи", "новости", "обсуждения", "все рецепты", "на горячее",
    "на десерт", "на завтрак", "на обед", "на ужин", "пп рецепты",
    "лучших", "лучшие", "подборка", "топ ", "10 ", "20 ", "5 ", "вариантов",
    "идей", "способов", "рецептов", "блюд", "закусок", "салатов", "десертов"
}

async def parse_menunedeli(ingredient: str, offset: int = 0) -> List[Dict]:
    """Поиск рецептов на menunedeli.ru (русские рецепты с фото).

    offset — сдвиг для получения разных рецептов при повторных запросах.
    """
    results = []
    url = f"https://menunedeli.ru/?s={quote(ingredient)}"
    print(f"menunedeli URL: {url}")

    try:
        async with aiohttp.ClientSession(headers=HEADERS) as session:
            async with session.get(url, proxy=PARSER_PROXY, timeout=30, ssl=False) as response:
                print(f"menunedeli статус: {response.status}")
                if response.status != 200:
                    print("menunedeli: статус не 200")
                    return results

                html = await response.text()
                print(f"menunedeli HTML: {len(html)} bytes")

                soup = BeautifulSoup(html, "html.parser")
                candidates = []

                # menunedeli: ищем статьи <article>
                articles = soup.find_all("article")
                print(f"menunedeli статей: {len(articles)}")

                for article in articles:
                    title_tag = article.find(["h2", "h3", "h1"])
                    if not title_tag:
                        continue
                    title = title_tag.get_text(strip=True)
                    if len(title) < 5:
                        continue

                    # ФИЛЬТРУЕМ подборки и статьи (оставляем только конкретные рецепты)
                    title_lower = title.lower()
                    # Пропускаем если в заголовке есть цифра + "рецепт" (подборка)
                    import re
                    if re.search(r'\d+\s+(?:рецептов|рецепта|блюд|вариантов|идей|способов)', title_lower):
                        print(f"menunedeli ПРОПУСК (подборка): {title[:60]}")
                        continue
                    # Пропускаем если есть слова из BAD_WORDS
                    if any(word in title_lower for word in BAD_WORDS):
                        print(f"menunedeli ПРОПУСК (bad word): {title[:60]}")
                        continue
                    # Пропускаем если заголовок заканчивается на множественное число (подборка)
                    if any(title_lower.endswith(end) for end in ['ов', 'ами', 'ах', 'ы']):
                        # Но не пропускаем если это явно один рецепт
                        pass  # Пока оставляем, проверим по ссылке

                    a = article.find("a", href=True)
                    if not a:
                        continue
                    href = a.get("href", "")
                    # Пропускаем категории, теги, авторов
                    if "/category/" in href or "/tag/" in href or "/author/" in href:
                        continue
                    # Пропускаем если в URL нет /recipe/ — значит это не рецепт
                    if "/recipe/" not in href:
                        print(f"menunedeli ПРОПУСК (не рецепт): {href}")
                        continue

                    # Делаем ссылку абсолютной
                    if href.startswith("/"):
                        link = f"https://menunedeli.ru{href}"
                    elif href.startswith("http"):
                        link = href
                    else:
                        link = f"https://menunedeli.ru/{href}"

                    candidates.append({
                        "site": "Меню недели",
                        "title": title,
                        "link": link,
                        "ingredients": "",
                        "instructions": "",
                        "thumb": ""
                    })

                # Убираем дубликаты
                seen_links = set()
                unique_candidates = []
                for c in candidates:
                    if c["link"] not in seen_links:
                        seen_links.add(c["link"])
                        unique_candidates.append(c)

                candidates = unique_candidates
                print(f"menunedeli уникальных рецептов: {len(candidates)}")
                for i, c in enumerate(candidates[:5]):
                    print(f"  [{i}] {c['title'][:60]}")

                # Возвращаем с учётом offset (ротация)
                if candidates:
                    idx = offset % len(candidates)
                    results.append(candidates[idx])
                    print(f"menunedeli ВЗЯЛ [{idx}]: {candidates[idx]['title']}")

    except Exception as e:
        print(f"menunedeli ОШИБКА: {e}")
        import traceback
        traceback.print_exc()

    print(f"menunedeli результатов: {len(results)}")
    return results
