# Бот оплаты Trixx Plus. pip install requests firebase-admin
# Переменная BOT_TOKEN (от @BotFather) и файл serviceAccount.json (Firebase → Project settings → Service accounts)
import os, re, time, json, hashlib, requests, firebase_admin
from http.server import BaseHTTPRequestHandler, HTTPServer
from firebase_admin import credentials, firestore, auth

PRICE = 150  # звёзд за 30 дней, как PLUS_PRICE на сайте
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

def handle(u):
    if q := u.get("pre_checkout_query"):
        ok = q["currency"] == "XTR" and q["total_amount"] == PRICE
        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=ok,
           **({} if ok else {"error_message": "Цена изменилась, откройте счёт заново"}))
        return
    m = u.get("message")
    if not m:
        return
    chat, text = m["chat"]["id"], m.get("text", "")
    if p := m.get("successful_payment"):
        until = p.get("subscription_expiration_date", time.time() + 2592000)
        db.collection("plus").document(p["invoice_payload"]).set({
            "until": int(until * 1000), "tg": m["from"]["id"],
            "charge": p["telegram_payment_charge_id"]})
        say(chat, "Trixx Plus активен ⭐ Вернитесь на сайт.")
    elif r := m.get("refunded_payment"):
        db.collection("plus").document(r["invoice_payload"]).set({"until": 0})
    elif text.startswith("/start "):
        uid = text.split()[1]
        if not re.fullmatch(r"[A-Za-z0-9]{10,64}", uid):
            return
        try:
            email = auth.get_user(uid).email
        except auth.UserNotFoundError:
            return say(chat, "Аккаунт не найден.")
        link = tg("createInvoiceLink", title="Trixx Plus", description=f"Подписка для {email}",
                  payload=uid, currency="XTR", subscription_period=2592000,
                  prices=[{"label": "30 дней", "amount": PRICE}])
        say(chat, "Подписка на 30 дней с автопродлением:", reply_markup={
            "inline_keyboard": [[{"text": f"Оплатить {PRICE} ⭐", "url": link}]]})
    elif text.startswith("/terms"):
        say(chat, "Trixx Plus: доп. цвета и значок на 30 дней. Отмена: Telegram → Настройки → Мои звёзды.")
    elif text.startswith("/paysupport"):
        say(chat, "По вопросам оплаты и возврата напишите: @ВАШ_КОНТАКТ")
    else:
        say(chat, "Откройте на сайте Настройки → Plus и нажмите кнопку покупки.")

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
