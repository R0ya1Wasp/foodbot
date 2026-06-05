import json
import time
import random
import asyncio
import threading
import requests

from config import VK_TOKEN, VK_GROUP_ID, PARSER_PROXY, INGREDIENT_RU_TO_EN
from database import init_db, get_user, update_city, update_radius
from parsers import parse_themealdb, parse_spoonacular, parse_menunedeli

VK_API_URL = "https://api.vk.com/method"
API_VERSION = "5.199"

if not VK_TOKEN or VK_TOKEN == "ВАШ_VK_TOKEN_ЗДЕСЬ":
    raise ValueError("Заполни VK_TOKEN в config.py!")
if VK_GROUP_ID == 0:
    raise ValueError("Заполни VK_GROUP_ID в config.py!")

_parser_loop = None

def _ensure_loop():
    global _parser_loop
    if _parser_loop is None or _parser_loop.is_closed():
        _parser_loop = asyncio.new_event_loop()
        threading.Thread(target=_parser_loop.run_forever, daemon=True).start()
    return _parser_loop

def _run_async(coro):
    loop = _ensure_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=60)


def vk_api_call(method, params):
    url = f"{VK_API_URL}/{method}"
    params.update({"access_token": VK_TOKEN, "v": API_VERSION})
    try:
        resp = requests.post(url, data=params, timeout=30)
        data = resp.json()
        if "error" in data:
            print(f"VK API error [{method}]: {data['error']}")
            return None
        return data.get("response")
    except Exception as e:
        print(f"VK API request failed [{method}]: {e}")
        return None


def send_message(peer_id, text, keyboard=None):
    params = {
        "peer_id": peer_id,
        "message": text,
        "random_id": random.randint(-2147483648, 2147483647),
    }
    if keyboard:
        params["keyboard"] = json.dumps(keyboard, ensure_ascii=False)
    result = vk_api_call("messages.send", params)
    if result:
        print(f"Отправлено peer_id={peer_id}")
    else:
        print(f"ОШИБКА отправки peer_id={peer_id}")


def main_keyboard():
    return {
        "one_time": False,
        "inline": False,
        "buttons": [
            [{"action": {"type": "text", "label": "🍳 Найти рецепт"}, "color": "primary"}]
        ]
    }

user_states = {}
user_offsets = {}

def set_state(user_id, state): user_states[user_id] = state
def get_state(user_id): return user_states.get(user_id, None)
def clear_state(user_id): user_states.pop(user_id, None)

def get_offset(user_id, site_name: str) -> int:
    key = f"{user_id}_{site_name}"
    return user_offsets.get(key, 0)

def increment_offset(user_id, site_name: str):
    key = f"{user_id}_{site_name}"
    user_offsets[key] = user_offsets.get(key, 0) + 1


def translate_ingredient(ingredient: str) -> str:
    ing = ingredient.lower().strip()
    if ing in INGREDIENT_RU_TO_EN:
        return INGREDIENT_RU_TO_EN[ing]
    for ru, en in INGREDIENT_RU_TO_EN.items():
        if ru in ing or ing in ru:
            return en
    return ing


async def handle_search(peer_id, user_id, ingredient):
    en_ingredient = translate_ingredient(ingredient)
    print(f"Поиск: '{ingredient}' -> '{en_ingredient}'")
    send_message(peer_id, f"🔍 Ищу рецепты с: {ingredient}\nПодождите 5-10 секунд...")

    off_themealdb = get_offset(user_id, "TheMealDB")
    off_spoonacular = get_offset(user_id, "Spoonacular")
    off_menunedeli = get_offset(user_id, "Меню недели")

    results = {
        "TheMealDB": await parse_themealdb(en_ingredient, offset=off_themealdb),
        "Spoonacular": await parse_spoonacular(en_ingredient, offset=off_spoonacular),
        "Меню недели": await parse_menunedeli(ingredient, offset=off_menunedeli),
    }

    increment_offset(user_id, "TheMealDB")
    increment_offset(user_id, "Spoonacular")
    increment_offset(user_id, "Меню недели")

    final_results = []
    for site_name, site_results in results.items():
        if site_results:
            final_results.append(site_results[0])
            print(f"БЕРЁМ {site_name}: {site_results[0]['title']}")

    if not final_results:
        text = (
            f"😕 Ничего не найдено по запросу: {ingredient}\n\n"
            f"Попробуй другой ингредиент:\n"
            f"курица, яйцо, картошка, помидор, говядина, сыр, рис, макароны"
        )
        send_message(peer_id, text, keyboard=main_keyboard())
        return

    send_message(peer_id, f"✅ Найдено {len(final_results)} рецептов!", keyboard=main_keyboard())

    for item in final_results:
        text = f"🍽 {item['title']}\n\n"
        if item.get('ingredients'):
            text += f"📝 Ингредиенты: {item['ingredients'][:150]}...\n\n"
        if item.get('instructions'):
            text += f"👨‍🍳 {item['instructions'][:150]}...\n\n"
        text += f"🔗 {item['link']}\n"
        text += f"📌 Источник: {item['site']}"
        send_message(peer_id, text)
        await asyncio.sleep(0.5)

    send_message(peer_id, "🏁 Готово! Напиши другой ингредиент или нажми 🍳 Найти рецепт", keyboard=main_keyboard())


async def handle_start(peer_id, user_id):
    text = (
        "👋 Привет! Я бот для поиска рецептов.\n\n"
        "🍳 Напиши ингредиент на русском — я найду рецепты!\n\n"
        "Примеры:\n"
        "• курица\n"
        "• яйцо\n"
        "• картошка\n"
        "• помидор\n"
        "• говядина\n"
        "• сыр"
    )
    send_message(peer_id, text, keyboard=main_keyboard())


async def handle_text(peer_id, user_id, text, attachments=None):
    msg = text.strip().lower()
    state = get_state(user_id)
    print(f"[{user_id}] {text!r} | state={state}")

    if state == "waiting_ingredient":
        ingredient = text.strip()
        clear_state(user_id)
        await handle_search(peer_id, user_id, ingredient)
        return

    if msg in ("🍳 найти рецепт", "найти", "рецепт", "поиск"):
        set_state(user_id, "waiting_ingredient")
        send_message(peer_id, "🍳 Напиши ингредиент на русском:\nНапример: курица, яйцо, картошка, помидор")
    elif msg in ("/start", "старт", "привет", "hello"):
        await handle_start(peer_id, user_id)
    else:
        if len(text.strip()) > 1 and len(text.strip()) < 30 and not text.startswith("/"):
            await handle_search(peer_id, user_id, text.strip())
        else:
            send_message(peer_id, "Не понял. Напиши ингредиент или нажми 🍳 Найти рецепт", keyboard=main_keyboard())


def get_long_poll_server():
    resp = vk_api_call("groups.getLongPollServer", {"group_id": VK_GROUP_ID})
    if resp:
        print(f"Long Poll сервер получен: {resp.get('server')}")
        return resp["server"], resp["key"], resp["ts"]
    print("Не удалось получить Long Poll сервер!")
    return None, None, None


def check_token():
    print("Проверка токена...")
    resp = vk_api_call("groups.getById", {"group_id": VK_GROUP_ID})
    if resp:
        if isinstance(resp, list) and len(resp) > 0:
            group = resp[0]
            print(f"Группа: {group.get('name')} (id={group.get('id')})")
        elif isinstance(resp, dict):
            print(f"Ответ groups.getById: {json.dumps(resp, ensure_ascii=False)[:200]}")
        else:
            print(f"Неожиданный формат ответа: {type(resp)}")
    else:
        print("Не удалось получить информацию о группе.")

    print("Проверка доступа к сообщениям...")
    resp = vk_api_call("messages.getConversations", {"count": 1})
    if resp:
        print(f"Доступ к сообщениям есть.")
    else:
        print("Нет доступа к сообщениям.")


def poll_messages():
    check_token()
    server, key, ts = get_long_poll_server()
    if not server:
        return

    print("Бот запущен. Жду сообщений в VK...")

    while True:
        try:
            resp = requests.get(f"{server}?act=a_check&key={key}&ts={ts}&wait=25", timeout=35)
            data = resp.json()

            if "failed" in data:
                print(f"Long Poll failed: {data}")
                server, key, ts = get_long_poll_server()
                if not server:
                    time.sleep(5)
                    continue
                ts = data.get("ts", ts)
                continue

            ts = data.get("ts", ts)
            updates = data.get("updates", [])

            if updates:
                print(f"Получено {len(updates)} обновлений")

            for update in updates:
                print(f"RAW UPDATE: {json.dumps(update, ensure_ascii=False)}")

                if update.get("type") == "message_new":
                    obj = update.get("object", {})
                    msg = obj.get("message", obj)
                    if not msg or not isinstance(msg, dict):
                        print(f"Не удалось найти message в object.")
                        continue

                    peer_id = msg.get("peer_id")
                    user_id = msg.get("from_id")
                    text = msg.get("text", "")
                    attachments = msg.get("attachments", [])

                    print(f"Сообщение от user_id={user_id} peer_id={peer_id}: {text!r}")

                    if not text and not attachments:
                        print("Сообщение без текста и вложений — пропускаю")
                        continue

                    if text:
                        _run_async(handle_text(peer_id, user_id, text, attachments))

        except KeyboardInterrupt:
            print("Бот остановлен")
            break
        except Exception as e:
            print(f"Ошибка: {e}")
            time.sleep(5)


if __name__ == "__main__":
    asyncio.run(init_db())
    poll_messages()
