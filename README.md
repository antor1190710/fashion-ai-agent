# 🛍️ Fashion AI Agent (বাংলা)

আপনার ফ্যাশন ব্যবসার জন্য **নিজস্ব সার্ভারে হোস্টেড, বাংলা কথা বলা Messenger AI এজেন্ট**। কোনো বাইরের AI API লাগে না — পুরো মডেল আপনার ল্যাপটপে [Ollama](https://ollama.com) দিয়ে চলে। কাস্টমার সাপোর্ট দেবে, আর স্বয়ংক্রিয়ভাবে অর্ডার নেবে ও SQLite-এ সেভ করবে।

---

## ✨ ফিচার

- 📩 **Facebook Messenger** ইন্টিগ্রেশন (webhook verify + send API)
- 🤖 **লোকাল LLM** — Ollama + `qwen2.5:7b` (বা `gemma2:9b`, `llama3.1:8b` — যেকোনোটা)
- 🛒 **ডিটারমিনিস্টিক অর্ডার ফ্লো** (স্টেট মেশিন) — LLM ভুল করলেও অর্ডার সঠিক থাকবে
- 🗄️ **SQLite ডাটাবেজ** — customers, orders, conversation state, message log
- 🖥️ **অ্যাডমিন ড্যাশবোর্ড** (`/admin/orders`) — অর্ডার দেখা, স্ট্যাটাস পরিবর্তন
- 📦 **প্রোডাক্ট ক্যাটালগ** JSON ফাইলে — সহজে এডিট
- 🧪 **টেস্ট সহ** — অর্ডার ফ্লো টেস্ট LLM ছাড়াই পাস করে
- 🐳 **Docker** সাপোর্ট

---

## 🏗️ আর্কিটেকচার

```
Facebook Messenger
        │
        │ HTTPS webhook
        ▼
    ngrok / cloudflared
        │
        ▼
    FastAPI (আপনার ল্যাপটপ, port 8000)
     ├── Agent (state machine + intent classifier)
     ├── Ollama (localhost:11434)  ←  qwen2.5:7b
     ├── SQLite (./data/agent.db)
     └── Admin dashboard
```

---

## 🚀 শুরু করার আগে — যা লাগবে

1. **ল্যাপটপ:** 16 GB RAM রেকমেন্ডেড (8 GB হলে ছোট মডেল `qwen2.5:3b` ব্যবহার করুন)
2. **Python 3.10+**
3. **Ollama** ইনস্টল: https://ollama.com/download
4. **ngrok** অ্যাকাউন্ট (ফ্রি): https://dashboard.ngrok.com
5. **Meta for Developers** অ্যাকাউন্ট + একটা Facebook Page
6. **Meta App** তৈরি (Messenger product সহ)

---

## 📦 ধাপ ১ — প্রজেক্ট সেটআপ

```bash
git clone <your-repo-url> fashion-ai-agent
cd fashion-ai-agent
cp .env.example .env
make install
```

---

## 🧠 ধাপ ২ — Ollama + মডেল

```bash
# Ollama ইনস্টল করার পর:
ollama serve          # (নতুন টার্মিনালে) ব্যাকগ্রাউন্ডে চলবে
ollama pull qwen2.5:7b
# যাচাই:
ollama run qwen2.5:7b "হ্যালো, তুমি বাংলা বলো?"
```

**কোন মডেল বাছবেন?**

| মডেল | RAM | বাংলা কোয়ালিটি | গতি |
|---|---|---|---|
| `qwen2.5:3b` | ~3 GB | মাঝারি | খুব দ্রুত |
| `qwen2.5:7b` ✅ | ~5 GB | ভালো | দ্রুত |
| `gemma2:9b` | ~6 GB | ভালো | মাঝারি |
| `llama3.1:8b` | ~5 GB | মোটামুটি | দ্রুত |

`.env`-এ `OLLAMA_MODEL` আপডেট করুন।

---

## 🌐 ধাপ ৩ — ngrok দিয়ে পাবলিক URL

```bash
# টার্মিনাল ১: অ্যাপ চালু করুন
make run

# টার্মিনাল ২: ngrok টানেল
ngrok http 8000
```

ngrok একটা URL দেবে, যেমন:
```
https://abcd-1234.ngrok-free.app
```
এটা কপি করে রাখুন — Meta-তে দিতে হবে।

---

## 📘 ধাপ ৪ — Facebook Page + Meta App সেটআপ

### ৪.১ Facebook Page বানান
https://facebook.com/pages/create — ব্যবসার নামে একটা Page।

### ৪.২ Meta App বানান
1. https://developers.facebook.com/apps → **Create App**
2. Use case: **Other** → Type: **Business**
3. App name দিন (যেমন "MyShop Agent")

### ৪.৩ Messenger প্রোডাক্ট যোগ করুন
App Dashboard → **Add Product** → **Messenger** → **Set up**

### ৪.৪ Page Access Token
Messenger → **Settings** → **Access Tokens** → আপনার Page সিলেক্ট করে **Generate Token**
→ এই টোকেনটা `.env`-এর `PAGE_ACCESS_TOKEN`-এ রাখুন।

### ৪.৫ App Secret
**Settings → Basic** → **App Secret → Show** → `.env`-এর `APP_SECRET`-এ রাখুন।

### ৪.৬ Webhook কনফিগার করুন
Messenger → **Settings** → **Webhooks** → **Add Callback URL**
- **Callback URL:** `https://<আপনার-ngrok-url>/webhook`
- **Verify Token:** `.env`-এর `VERIFY_TOKEN`-এ যা আছে (ডিফল্ট `my_local_verify_token_123`)
- **Subscribe fields:** `messages`, `messaging_postbacks`

তারপর **Add Subscriptions** → আপনার Page সাবস্ক্রাইব করুন, ফিল্ড `messages`।

---

## ▶️ চালু করুন

```bash
# টার্মিনাল ১
ollama serve

# টার্মিনাল ২
make run

# টার্মিনাল ৩
ngrok http 8000
```

এখন Facebook Messenger থেকে আপনার Page-এ মেসেজ পাঠান — এজেন্ট উত্তর দেবে! 🎉

---

## 💬 কাস্টমার যেভাবে কথা বলবে (উদাহরণ)

```
কাস্টমার: হ্যালো
এজেন্ট:   আসসালামু আলাইকুম! স্বাগতম...

কাস্টমার: টি-শার্টের দাম কত?
এজেন্ট:   (LLM ক্যাটালগ থেকে তথ্য দিয়ে বাংলায় উত্তর)

কাস্টমার: একটা অর্ডার দিতে চাই
এজেন্ট:   আমাদের প্রোডাক্ট: ... কোন প্রোডাক্ট?
কাস্টমার: TSH-001
এজেন্ট:   কোন সাইজ? (S/M/L/XL)
... [name, phone, address, confirm] ...
এজেন্ট:   ✅ অর্ডার কনফার্ম, অর্ডার নম্বর #12
```

---

## 🖥️ অ্যাডমিন ড্যাশবোর্ড

ব্রাউজারে: `http://localhost:8000/admin/orders?token=<ADMIN_TOKEN>`

যেখানে `<ADMIN_TOKEN>` = `.env`-এর `ADMIN_TOKEN`।

অর্ডার দেখতে, ফিল্টার করতে (pending/confirmed/shipped/delivered/cancelled), স্ট্যাটাস পরিবর্তন করতে পারবেন।

---

## 🧪 টেস্ট

```bash
make test     # সব টেস্ট (LLM ছাড়াই — fake Ollama)
make lint
```

লোকালি ওয়েবহুক সিমুলেট:

```bash
python scripts/simulate_message.py "অর্ডার দিতে চাই"
python scripts/simulate_message.py "TSH-001"
python scripts/simulate_message.py "M"
# ...
```

---

## 🛍️ ক্যাটালগ এডিট

`data/catalog.json` এডিট করুন:

```json
{
  "sku": "NEW-001",
  "name": "নতুন শাড়ি",
  "category": "শাড়ি",
  "price": 1500,
  "sizes": ["Free"],
  "colors": ["লাল", "নীল"],
  "description": "বর্ণনা...",
  "stock": 10
}
```

সার্ভার reload মোডে থাকলে অটো রিলোড হবে।

---

## 🐳 Docker (ঐচ্ছিক)

```bash
# Ollama হোস্টে চালু রাখুন, তারপর:
docker compose up --build
```

`docker-compose.yml` কন্টেইনার থেকে হোস্টের Ollama-তে পৌঁছায় (`host.docker.internal`).

---

## 🔒 নিরাপত্তা টিপস

- প্রোডাকশনে `APP_SECRET` অবশ্যই সেট করুন (webhook signature verify হবে)
- `ADMIN_TOKEN` দীর্ঘ এবং র‍্যান্ডম রাখুন
- `.env` কখনো git-এ কমিট করবেন না (`.gitignore`-এ যোগ করা আছে)
- ngrok-এর ফ্রি টিয়ারে URL বদলায় — প্রোডাকশনে `cloudflared tunnel` বা স্থায়ী VPS ব্যবহার করুন

---

## 🗺️ পরবর্তী ধাপ (ভবিষ্যত আইডিয়া)

- প্রোডাক্টের ছবি ক্যাটালগে + Messenger-এ পাঠানো
- quick replies / persistent menu
- Payment gateway ইন্টিগ্রেশন (bKash, Nagad)
- Voice message → Whisper → টেক্সট → এজেন্ট
- Delivery API (Pathao, RedX) ইন্টিগ্রেশন

---

## 📜 লাইসেন্স

MIT
