import os
import requests
import telebot
from telebot import types

TOKEN = os.environ["BOT_TOKEN"]
WEBAPP_URL = "https://sp1linterlavka2-create.github.io/rnernber-ii/"  # <-- впиши СВОЙ адрес из этапа 2

bot = telebot.TeleBot(TOKEN)
APP_NAME = "rnernber"
AU = requests.get("https://api.audius.co", timeout=10).json()["data"][0]

# Главное меню внизу экрана
MENU = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
MENU.add("🎵 Музыка", "🖼 Нейросеть")

# Состояние: какой раздел выбрал пользователь
waiting = {}  # chat_id -> "music" | "img"

def audius_search(q, limit=5):
    r = requests.get(f"{AU}/v1/tracks/search",
                     params={"query": q, "app_name": APP_NAME}, timeout=20).json()
    seen, tracks = set(), []
    for t in r.get("data", []):
        if not t.get("is_streamable"):
            continue
        key = (t["title"].strip().lower(),
               t.get("user", {}).get("name", "").strip().lower())
        if key in seen:
            continue
        seen.add(key)
        tracks.append(t)
    tracks.sort(key=lambda t: t.get("play_count", 0), reverse=True)
    return tracks[:limit]

def fmt_results(tracks):
    lines = ["🎧 Вот 5 самых популярных вариантов — жми на нужный:\n"]
    for i, t in enumerate(tracks, 1):
        dur = t.get("duration", 0)
        plays = t.get("play_count", 0)
        if plays >= 1_000_000:
            plays_str = f"{plays / 1_000_000:.1f}M"
        elif plays >= 1_000:
            plays_str = f"{plays / 1_000:.1f}K"
        else:
            plays_str = str(plays)
        artist = t.get("user", {}).get("name", "?")
        lines.append(f"{i}. {artist} — {t['title']} · {dur // 60}:{dur % 60:02d} · ▶ {plays_str}")
    return "\n".join(lines)

@bot.message_handler(commands=["start"])
def start(m):
    bot.send_message(m.chat.id,
        "✨ Добро пожаловать в RNERNBER II!\n\n"
        "🎵 Музыка — полные песни, бесплатно\n"
        "🖼 Нейросеть — генерация картинок\n\n"
        "Выбери раздел кнопкой ниже 👇",
        reply_markup=MENU)

@bot.message_handler(func=lambda m: True, content_types=["text"])
def router(m):
    text = m.text.strip()

    if text == "🎵 Музыка":
        waiting[m.chat.id] = "music"
        return bot.send_message(m.chat.id,
            "🎵 Напишите название песни либо исполнителя")
    if text == "🖼 Нейросеть":
        waiting[m.chat.id] = "img"
        return bot.send_message(m.chat.id,
            "🖼 Опиши, что нарисовать — например: неоновый кот в Токио ночью")

    mode = waiting.get(m.chat.id)
    if mode == "img":
        waiting.pop(m.chat.id, None)
        return do_img(m, text)
    return do_music_search(m, text)

def do_music_search(m, q):
    if len(q) < 2:
        return bot.send_message(m.chat.id, "🎵 Напишите название песни либо исполнителя")
    bot.send_chat_action(m.chat.id, "typing")
    try:
        tracks = audius_search(q)
    except Exception:
        return bot.send_message(m.chat.id,
            "Сеть Audius не отвечает, попробуйте ещё раз через минуту")
    if not tracks:
        return bot.send_message(m.chat.id,
            "😕 Ничего не нашлось. Попробуйте другой запрос — "
            "в Audius в основном независимые артисты")
    kb_m = types.InlineKeyboardMarkup(row_width=1)
    for i, t in enumerate(tracks, 1):
        artist = t.get("user", {}).get("name", "?")
        kb_m.add(types.InlineKeyboardButton(
            f"{i}. {artist} — {t['title'][:45]}",
            callback_data=f"au:{t['id']}"))
    bot.send_message(m.chat.id, fmt_results(tracks), reply_markup=kb_m)

@bot.callback_query_handler(func=lambda c: c.data.startswith("au:"))
def pick_track(c):
    tid = c.data.split(":")[1]
    try:
        t = requests.get(f"{AU}/v1/tracks/{tid}",
                         params={"app_name": APP_NAME}, timeout=15).json()
        stream = f"{AU}/v1/tracks/{tid}/stream?app_name={APP_NAME}"
        art = t.get("artwork", {}).get("480x480") or t.get("artwork", {}).get("150x150")
        bot.send_audio(c.message.chat.id, stream,
                       performer=t.get("user", {}).get("name", ""),
                       title=t.get("title", ""),
                       caption="🎧 Полная версия · Audius",
                       thumb=art,
                       reply_markup=types.InlineKeyboardMarkup().add(
                           types.InlineKeyboardButton("↗ Открыть в Audius",
                                                      url=t.get("permalink", "https://audius.co"))))
    except Exception:
        bot.send_message(c.message.chat.id, "Не удалось загрузить трек, выберите другой")
    bot.answer_callback_query(c.id)

def do_img(m, prompt):
    if len(prompt) < 3:
        return bot.send_message(m.chat.id,
            "🖼 Опиши, что нарисовать — например: неоновый кот в Токио ночью")
    bot.send_chat_action(m.chat.id, "upload_photo")
    bot.send_message(m.chat.id, "⏳ Рисую…")
    url = ("https://image.pollinations.ai/prompt/" + requests.utils.quote(prompt)
           + "?width=1024&height=1024&nologo=true&model=flux")
    bot.send_photo(m.chat.id, url, caption="✨ " + prompt[:200])

print("RNERNBER II bot is running")
bot.infinity_polling()
