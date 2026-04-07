# 🎓 FinAI — AI-Based Smart Expense & Financial Planner for Students

> **Stack:** Flask · MongoDB · Built-in AI Advisor · Vanilla JS

---

## 🚀 Features

| Feature | Description |
|---|---|
| **Student Login / Register** | Secure auth with hashed passwords — each user sees only their own data |
| **AI Budget Advisor** | Built-in smart AI — warns, suggests, and guides based on your real data |
| **Expense Tracking** | Log expenses by category, date, tags — all saved to MongoDB |
| **Budget Limits** | Set per-category budgets with visual progress bars and alerts |
| **Savings Goals** | Create goals, track progress, get time estimates |
| **AI Insights** | Personalized warnings, tips, and analysis for your spending |
| **Budget Tricks** | 12 proven student money-saving strategies |
| **Financial Roadmap** | Step-by-step guide from student to financially free |
| **MongoDB** | Full persistent storage — view all data in MongoDB Compass |

---

## ⚙️ Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Start MongoDB
Make sure MongoDB is running locally:
```bash
# Linux/Mac
mongod --dbpath /data/db

# Windows
mongod

# Or use MongoDB Atlas — update MONGO_URI in .env
```

### 3. Configure environment
```bash
cp .env.example .env
# Edit .env — update MONGO_URI if needed
```

### 4. Run the app
```bash
python app.py
```

Visit: **http://localhost:5000**

---

## 🗂️ Project Structure
```
FinAI/
├── app.py                  # Flask backend — all routes + free AI logic
├── requirements.txt        # Python dependencies
├── .env.example            # Environment template
└── templates/
    ├── login.html          # Login & Register page
    └── index.html          # Main dashboard app
```

---

## 🗄️ MongoDB Collections

All data is stored in the `finai_student` database:

| Collection | Description |
|---|---|
| `users` | Registered student accounts (hashed passwords) |
| `profile` | Student profile — name, income, college, year |
| `expenses` | All expense records with user_id |
| `budgets` | Per-category monthly budget limits |
| `goals` | Savings goals with progress |

### Viewing in MongoDB Compass
1. Open MongoDB Compass
2. Connect to: `mongodb://localhost:27017/`
3. Open database: `finai_student`
4. Browse any collection to see your data

---

## 🔌 API Endpoints

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Sign in |
| POST | `/api/auth/logout` | Sign out |
| GET  | `/api/auth/me` | Current user |

### Data (all require login)
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/api/expenses` | List / add expenses |
| PUT/DELETE | `/api/expenses/:id` | Update / delete |
| GET/POST | `/api/budgets` | List / set budgets |
| POST | `/api/budgets/bulk` | Set all budgets at once |
| GET/POST | `/api/goals` | List / add goals |
| PUT/DELETE | `/api/goals/:id` | Update / delete goal |
| GET/PUT | `/api/profile` | Get / update profile |
| GET | `/api/analytics` | Dashboard analytics |
| GET | `/api/forecast` | Month-end forecast |
| GET | `/api/insights` | AI-generated insights |
| POST | `/api/chat` | AI advisor chat |

---

## 🤖 AI Features (No API Key Required)

The AI advisor is fully built-in — no paid service needed:

1. **Smart Warnings** — Detects overspending, budget breaches, tight daily limits
2. **Personalized Advice** — Uses your real MongoDB data (income, spending, goals)
3. **Budget Tricks** — 12 proven student finance strategies
4. **Financial Roadmap** — Step-by-step guide tailored to students
5. **Conversational Chat** — Ask anything about your budget
