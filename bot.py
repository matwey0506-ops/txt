# Бот оплаты Trixx Plus. pip install requests firebase-admin
# Переменная BOT_TOKEN (от @BotFather) и файл serviceAccount.json (Firebase → Project settings → Service accounts)
import os, re, time, json, threading, hashlib, requests, firebase_admin
from http.server import BaseHTTPRequestHandler, HTTPServer
from firebase_admin import credentials, firestore, auth

PRICE = 150  # звёзд за 30 дней, как PLUS_PRICE на сайте
SUPPORT = "@vukoge"  # ваш Telegram для вопросов и возвратов
# Бесплатный Plus: юзернеймы без @, через запятую
FREE = {"vukoge"}
FREE = {n.lower() for n in FREE}
API = f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/"
firebase_admin.initialize_app(credentials.Certificate(
    "/etc/secrets/serviceAccount.json" if os.path.exists("/etc/secrets/serviceAccount.json") else "serviceAccount.json"))
db = firestore.client()

def tg(method, **data):
    r = requests.post(API + method, json=data, timeout=60).json()
    if not r["ok"]:
        raise RuntimeError(r["description"])
    return r["result"]

def say(chat, text, **kw):
    tg("sendMessage", chat_id=chat, text=text, **kw)

# живые темы: сайт читает их из базы только при активном Plus
THEMES = {'aurora': '#fs{background:linear-gradient(135deg,var(--g1),var(--pc),var(--bg),var(--g2))!important;background-size:300% 300%!important;animation:lvA 12s ease-in-out infinite alternate!important}@keyframes lvA{from{background-position:0% 0%}to{background-position:100% 100%}}', 'waves': '#fs{background:radial-gradient(circle at 30% 30%,var(--pc),transparent 45%),radial-gradient(circle at 70% 70%,var(--g1),transparent 45%),var(--bg)!important;background-size:220% 220%!important;animation:lvW 9s ease-in-out infinite alternate!important}@keyframes lvW{from{background-position:0% 0%}to{background-position:100% 100%}}', 'neon': '#fs{background:repeating-linear-gradient(115deg,var(--bg) 0 14%,var(--pc) 22%,var(--bg) 30%)!important;background-size:260% 260%!important;animation:lvN 7s ease-in-out infinite alternate!important}@keyframes lvN{from{background-position:0% 0%}to{background-position:100% 100%}}'}

COMMANDS = [
    ("start", "Начать"), ("plus", "Купить или получить Plus"), ("status", "Моя подписка"),
    ("cancel", "Отключить автопродление"), ("resume", "Включить автопродление"),
    ("help", "Инструкция и частые вопросы"), ("terms", "Условия"), ("privacy", "Политика конфиденциальности"), ("notify", "Уведомления Telegram"), ("unnotify", "Отключить уведомления"), ("paysupport", "Проблема с оплатой")]

HELP = f"""📖 Инструкция

КАК ПОДКЛЮЧИТЬ PLUS
1. Откройте сайт и войдите в свой аккаунт.
2. Настройки → вкладка Plus → кнопка со звездой.
3. Откроется этот бот. Нажмите «Запустить» (Start).
4. Нажмите «Оплатить {PRICE} ⭐» и подтвердите.
5. Вернитесь на сайт, Plus включится сам.

ЧТО ДАЁТ PLUS
Slowed и Speed up*, эквалайзер и бас*, живые темы, итоги месяца, два цвета и значок. Срок 30 дней.
* зависит от режима плеера, телефона и сети, подробности на сайте.

УВЕДОМЛЕНИЯ
Бот может писать о заявках в друзья, приглашениях слушать вместе и скором окончании Plus.
Включить: сайт → Настройки → Ещё → «Подключить».
Отключить: /unnotify

АВТОПРОДЛЕНИЕ
Каждые 30 дней Telegram сам списывает {PRICE} ⭐.
Отключить: /cancel
Либо: Telegram → Настройки → Мои звёзды → подписки.
После отключения Plus работает до конца оплаченного срока. Деньги за него не возвращаются сами.
Включить обратно: /resume

ГДЕ ВЗЯТЬ ЗВЁЗДЫ
Telegram → Настройки → Мои звёзды → купить.

ОПЛАТИЛ, А PLUS НЕТ
1. Подождите пару минут и обновите страницу.
2. Проверьте, что вошли в тот же аккаунт, с которого нажимали кнопку.
3. Отправьте /status.
4. Не платите второй раз. Напишите в поддержку: {SUPPORT}

БОТ ДОЛГО МОЛЧИТ
Он может «просыпаться» около минуты. Подождите.

ДРУГОЙ АККАУНТ САЙТА
Войдите в него на сайте и снова нажмите кнопку на вкладке Plus."""

TERMS = f"""Trixx Plus: {PRICE} ⭐ за 30 дней с автопродлением. Даёт Slowed и Speed up, эквалайзер, бас, живые темы, итоги месяца, цвета и значок на сайте. Часть функций зависит от телефона и сети.
Отключить автопродление можно в любой момент: /cancel. Возврат: напишите в поддержку {SUPPORT}."""

PRIVACY = f"""🔒 Политика конфиденциальности

ЧТО ХРАНИТ БОТ
• ваш числовой ID в Telegram;
• ID аккаунта на сайте;
• срок подписки и номер платежа;
• для бесплатного Plus: ваш юзернейм.
Email аккаунта сайта бот читает, чтобы показать его в счёте.
Пароль и данные банковской карты бот не получает.

ЗАЧЕМ
Чтобы включать Plus, управлять подпиской и разбираться с оплатой.

ЧТО ХРАНИТ САЙТ
Email для входа, плейлисты, историю прослушивания, подписки на артистов и другие данные, которые вы добавляете. Пароль обрабатывает Firebase (Google).
Администратор сайта видит email, дату регистрации, статус Plus, количество избранного и плейлистов и любимых артистов. Содержимое плейлистов и переписки он в панели не смотрит.

ГДЕ
База данных: Firebase (Google). Бот работает на Render. Оплата проходит через Telegram.

УДАЛЕНИЕ ДАННЫХ
Напишите {SUPPORT} и укажите email аккаунта. Перед этим отключите автопродление: /cancel.
Если вы включили уведомления, бот хранит ваш чат Telegram, чтобы их отправлять. Отключить: /unnotify.
Мы не продаём ваши данные."""

NEED_SITE = "Сначала откройте сайт: Настройки → Plus → кнопка со звездой. Так я узнаю ваш аккаунт."
FOREVER = 4102444800000  # 2100 год

def grant_free(chat, name, uid):
    ref = db.collection("free").document(name)
    old = (ref.get().to_dict() or {}).get("uid")
    if old and old != uid:
        revoke_free(old)  # один бесплатный аккаунт сайта на человека
    db.collection("plus").document(uid).set({"until": FOREVER, "tg": chat, "free": True})
    ref.set({"uid": uid})
    say(chat, "🎁 Для вас Plus бесплатный: 0 ⭐. Уже включён, вернитесь на сайт.")

def revoke_free(uid):
    ref = db.collection("plus").document(uid)
    if (ref.get().to_dict() or {}).get("free"):
        ref.set({"until": 0})

def offer(chat, name, uid):
    if not uid:
        return say(chat, NEED_SITE)
    try:
        email = auth.get_user(uid).email
    except auth.UserNotFoundError:
        return say(chat, "Аккаунт сайта не найден.")
    if name in FREE:
        return grant_free(chat, name, uid)
    d = db.collection("plus").document(uid).get().to_dict() or {}
    if d.get("until", 0) > time.time() * 1000:
        return say(chat, "У этого аккаунта Plus уже активен. Подробности: /status")
    link = tg("createInvoiceLink", title="Trixx Plus", description=f"Подписка для {email}",
              payload=uid, currency="XTR", subscription_period=2592000,
              prices=[{"label": "30 дней", "amount": PRICE}])
    say(chat, f"Plus на 30 дней для {email}.\nАвтопродление каждые 30 дней, отключить: /cancel",
        reply_markup={"inline_keyboard": [[{"text": f"Оплатить {PRICE} ⭐", "url": link}]]})

def status(chat):
    uid = (db.collection("tg").document(str(chat)).get().to_dict() or {}).get("uid")
    if not uid:
        return say(chat, NEED_SITE)
    d = db.collection("plus").document(uid).get().to_dict() or {}
    until = d.get("until", 0) / 1000
    if d.get("free") and until:
        text = "🎁 Plus активен бесплатно."
    elif until > time.time():
        text = f"⭐ Plus активен до {time.strftime('%d.%m.%Y %H:%M', time.gmtime(until))} UTC."
    else:
        text = "Plus не активен. Купить: /plus"
    say(chat, text)

def renewal(chat, cancel):
    subs = db.collection("subs").document(str(chat)).get().to_dict() or {}
    done = 0
    for charge in subs.values():
        try:
            tg("editUserStarSubscription", user_id=chat,
               telegram_payment_charge_id=charge, is_canceled=cancel)
            done += 1
        except RuntimeError as e:
            print("Подписка:", e, flush=True)
    if not done:
        return say(chat, "Не нашёл подписку, которую можно изменить. Проверьте: Telegram → Настройки → "
                   f"Мои звёзды. Или напишите {SUPPORT}")
    say(chat, "Автопродление отключено. Plus работает до конца срока. Вернуть: /resume" if cancel
        else "Автопродление снова включено. Отключить: /cancel")

def handle(u):
    if q := u.get("pre_checkout_query"):
        ok = q["currency"] == "XTR" and q["total_amount"] == PRICE
        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=ok,
           **({} if ok else {"error_message": "Цена изменилась, откройте счёт заново"}))
        return
    m = u.get("message")
    if not m or m["chat"]["type"] != "private":
        return
    chat, text = m["chat"]["id"], m.get("text", "")
    name = m["from"].get("username", "").lower()
    if p := m.get("successful_payment"):
        uid = p["invoice_payload"]
        until = p.get("subscription_expiration_date", time.time() + 2592000)
        db.collection("plus").document(uid).set({"until": int(until * 1000), "tg": chat})
        if p.get("is_first_recurring"):
            db.collection("subs").document(str(chat)).set(
                {uid: p["telegram_payment_charge_id"]}, merge=True)
        return say(chat, "✅ Оплата прошла, Plus активен. Вернитесь на сайт.\n"
                   "Отключить автопродление: /cancel. Вопросы: /help")
    if r := m.get("refunded_payment"):
        return db.collection("plus").document(r["invoice_payload"]).set({"until": 0})

    words = text.split()
    if words and words[0].split("@")[0].lower() == "/start" and len(words) > 1 and words[1].startswith("notify_"):
        key = words[1][7:]
        tok = db.collection("linktokens").document(key)
        d = tok.get().to_dict() if re.fullmatch(r"[a-f0-9]{32}", key) else None
        if not d or time.time() * 1000 - d.get("ts", 0) > 3600000:
            return say(chat, "Ссылка устарела. Нажмите «Подключить» на сайте ещё раз.")
        db.collection("links").document(d["uid"]).set({"chat": chat, "ts": int(time.time() * 1000)})
        tok.delete()
        return say(chat, "🔔 Уведомления включены. Отключить: /unnotify")
    cmd = words[0].split("@")[0].lower() if words else ""
    saved = db.collection("tg").document(str(chat))
    if cmd == "/start" and len(words) > 1 and re.fullmatch(r"[A-Za-z0-9]{10,64}", words[1]):
        saved.set({"uid": words[1]})
        offer(chat, name, words[1])
    elif cmd == "/plus":
        offer(chat, name, (saved.get().to_dict() or {}).get("uid"))
    elif cmd == "/status":
        status(chat)
    elif cmd in ("/cancel", "/resume"):
        renewal(chat, cmd == "/cancel")
    elif cmd == "/notify":
        on = any(True for _ in db.collection("links").where("chat", "==", chat).stream())
        say(chat, "🔔 Уведомления включены. Отключить: /unnotify" if on else
            "Уведомления выключены. Включить: сайт → Настройки → Ещё → «Подключить».")
    elif cmd == "/unnotify":
        for d in db.collection("links").where("chat", "==", chat).stream():
            d.reference.delete()
        say(chat, "Уведомления отключены. Включить снова можно на сайте.")
    elif cmd == "/terms":
        say(chat, TERMS)
    elif cmd == "/privacy":
        say(chat, PRIVACY)
    elif cmd == "/paysupport":
        say(chat, f"Напишите {SUPPORT}: ваш email на сайте, дату оплаты и что случилось. "
                  "Пароль не присылайте.")
    elif cmd == "/start":
        say(chat, "Привет! Я бот Trixx Plus. Все команды есть в кнопке «Меню» слева от поля ввода.\n\n" + HELP)
    else:
        say(chat, HELP)

db.collection("premium").document("themes").set(THEMES)
# меню команд у поля ввода
tg("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
tg("setChatMenuButton", menu_button={"type": "commands"})
# кого убрали из FREE, у того бесплатный Plus отключается
for doc in db.collection("free").stream():
    if doc.id not in FREE:
        revoke_free(doc.to_dict()["uid"])
        doc.reference.delete()

SITE_URL = os.environ.get("SITE_URL", "")  # адрес сайта, чтобы в приглашении была ссылка

def push(doc):
    d = doc.to_dict()
    try:
        link = db.collection("links").document(d["to"]).get().to_dict()
        if link and time.time() * 1000 - d.get("ts", 0) < 86400000:
            who = (db.collection("profiles").document(d["from"]).get().to_dict() or {}).get("name") or "Друг"
            code = d.get("code", "")
            text = {
                "request": f"👋 {who} хочет добавить вас в друзья. Откройте сайт → Друзья.",
                "accepted": f"✅ {who} принял(а) вашу заявку в друзья.",
                "room": f"🎧 {who} зовёт слушать вместе! Код комнаты: {code}\n"
                        + (f"{SITE_URL}#room-{code}" if SITE_URL else "Сайт → Друзья → Слушать вместе."),
            }.get(d.get("kind"))
            if text:
                say(link["chat"], text)
    except Exception as e:
        print("Уведомление:", type(e).__name__, flush=True)
    finally:
        doc.reference.delete()

def on_notify(docs, changes, read_time):
    for c in changes:
        if c.type.name == "ADDED":
            push(c.document)

db.collection("notify").where("sent", "==", False).on_snapshot(on_notify)

def remind():  # за 3 дня до конца срока
    while True:
        try:
            now = time.time() * 1000
            for doc in db.collection("plus").where("until", ">", now).where("until", "<", now + 259200000).stream():
                d = doc.to_dict()
                if d.get("free") or d.get("warned") == d["until"] or not d.get("tg"):
                    continue
                day = time.strftime("%d.%m.%Y", time.gmtime(d["until"] / 1000))
                say(d["tg"], f"⏳ Trixx Plus действует до {day}. Если автопродление включено, спишется {PRICE} ⭐. Не нужно? Отправьте /cancel.")
                doc.reference.update({"warned": d["until"]})
        except Exception as e:
            print("Напоминание:", type(e).__name__, flush=True)
        time.sleep(3600)

threading.Thread(target=remind, daemon=True).start()

SECRET = hashlib.sha256(os.environ["BOT_TOKEN"].encode()).hexdigest()  # проверка, что пишет Telegram

class Hook(BaseHTTPRequestHandler):
    def reply(self, code):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        self.reply(200)

    def do_HEAD(self):
        self.reply(200)

    def do_POST(self):
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
            return self.reply(403)
        try:
            handle(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply(200)
        except Exception as e:
            print("Ошибка:", type(e).__name__, flush=True)
            self.reply(500)  # Telegram пришлёт апдейт ещё раз

if url := os.environ.get("RENDER_EXTERNAL_URL"):  # Render Web Service: вебхук
    server = HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), Hook)
    tg("setWebhook", url=url, secret_token=SECRET)
    server.serve_forever()
else:  # компьютер, VPS или Background Worker: опрос
    tg("deleteWebhook")
    offset = 0
    while True:
        try:
            for u in tg("getUpdates", offset=offset, timeout=50):
                handle(u)
                offset = u["update_id"] + 1  # при ошибке апдейт придёт снова
        except Exception as e:
            print("Ошибка:", type(e).__name__, flush=True)
            time.sleep(3)
