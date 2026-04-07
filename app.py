from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from pymongo import MongoClient
from bson import ObjectId
from bson.errors import InvalidId
from werkzeug.security import generate_password_hash, check_password_hash
import os
import json
from datetime import datetime, date, timedelta
from collections import defaultdict
from functools import wraps
from dotenv import load_dotenv

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

uri = "mongodb+srv://richricky805:Isagi500k@aismart.tzcdzeo.mongodb.net/?appName=aiSmart"

client = MongoClient(uri, server_api=ServerApi('1'))

try:
    client.admin.command('ping')
    print("✅ Connected to MongoDB!")
except Exception as e:
    print("❌ Error:", e)

db = client["finai_student"]

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'finai-secret-key-change-in-production')

# ─── MongoDB Connection ────────────────────────────────────────────────────────
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb+srv://richricky805:Isagi500k@cluster02.nkwetle.mongodb.net/')
client_mongo = MongoClient(MONGO_URI)
db = client_mongo['finai_student']

users_col    = db['users']
expenses_col = db['expenses']
budgets_col  = db['budgets']
goals_col    = db['goals']
profile_col  = db['profile']

# ─── Categories & Constants ───────────────────────────────────────────────────
CATEGORIES = ['Food', 'Transport', 'Education', 'Entertainment', 'Shopping', 'Health', 'Utilities', 'Other']
CAT_ICONS  = {'Food':'🍛','Transport':'🚌','Education':'📚','Entertainment':'🎮','Shopping':'🛍️','Health':'💊','Utilities':'💡','Other':'📦'}

# ─── Auth Helpers ─────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized', 'redirect': '/login'}), 401
        return f(*args, **kwargs)
    return decorated

def current_user_id():
    return session.get('user_id')

def current_month():
    return date.today().strftime('%Y-%m')

# ─── Helpers ──────────────────────────────────────────────────────────────────
def serialize(doc):
    if doc is None:
        return None
    d = dict(doc)
    if '_id' in d:
        d['_id'] = str(d['_id'])
    if 'id' not in d:
        d['id'] = d['_id']
    if 'password' in d:
        del d['password']
    return d

def user_query(extra=None):
    q = {'user_id': current_user_id()}
    if extra:
        q.update(extra)
    return q

# ─── FREE AI ADVISOR ──────────────────────────────────────────────────────────
def free_ai_response(question, context):
    q = question.lower()
    spending   = context.get('spending', {})
    total_spent = context.get('total_spent', 0)
    income      = context.get('income', 0)
    remaining   = context.get('remaining', 0)
    days_left   = context.get('days_left', 0)
    budgets     = context.get('budgets', {})
    goals       = context.get('goals', [])
    name        = context.get('name', 'Student')
    over_budget = [c for c in CATEGORIES if (spending.get(c,0) > budgets.get(c,0) > 0)]
    top_cat     = max(spending, key=spending.get) if spending else None
    spent_pct   = round((total_spent / income * 100), 1) if income > 0 else 0
    daily_budget = round(remaining / days_left, 0) if days_left > 0 and remaining > 0 else 0

    if not income:
        return {'text': "⚙️ Please update your monthly income in the Profile section so I can give you accurate advice!", 'type': 'info'}

    # WARNINGS
    if any(w in q for w in ['warn', 'danger', 'alert', 'problem']):
        warnings = []
        if total_spent > income:
            warnings.append(f"🚨 OVERSPENT by ₹{total_spent - income:,.0f}! Stop non-essential spending immediately.")
        elif total_spent > income * 0.85:
            warnings.append(f"⚠️ Used {spent_pct}% of income. Only ₹{remaining:,.0f} left for {days_left} days!")
        for cat in over_budget:
            warnings.append(f"🔴 {CAT_ICONS.get(cat,'')} {cat} is ₹{spending[cat]-budgets[cat]:,.0f} over budget!")
        if daily_budget < 200 and days_left > 5:
            warnings.append(f"⚠️ Only ₹{daily_budget}/day left for {days_left} days. Very tight!")
        if not warnings:
            warnings.append("✅ No major warnings! Your spending looks healthy. Keep going!")
        return {'text': '\n\n'.join(warnings), 'type': 'warn' if len(warnings) > 1 else 'tip'}

    # OVERSPENDING
    if any(w in q for w in ['overspend', 'too much', 'spending too', 'over budget']):
        if total_spent > income:
            return {'text': f"🚨 YES — you're overspending!\n\nSpent ₹{total_spent:,.0f} vs income ₹{income:,.0f} — that's ₹{total_spent-income:,.0f} over.\n\n✂️ Cut immediately:\n• Stop ordering food — cook instead\n• Pause shopping & entertainment\n• Walk instead of autos for short distances", 'type': 'warn'}
        return {'text': f"{'⚠️ Getting close!' if spent_pct > 70 else '✅ You are fine!'}\n\nSpent ₹{total_spent:,.0f} ({spent_pct}% of income). ₹{remaining:,.0f} left for {days_left} days → ₹{daily_budget}/day.\n\n{'Avoid impulse purchases this week.' if spent_pct > 70 else 'Keep this pace and you will save well!'}", 'type': 'warn' if spent_pct > 70 else 'tip'}

    # SAVE MORE
    if 'save' in q and any(w in q for w in ['how', 'more', 'tips', 'way']):
        saveable = income * 0.2
        goal_str = f"\n\n🏆 Top goal: **{goals[0]['name']}** needs ₹{goals[0]['target'] - goals[0]['saved']:,.0f} more." if goals else ''
        return {'text': f"💡 **How to Save More (Your Numbers):**\n\n• Save 20% = ₹{saveable:,.0f}/month target\n• Your daily limit: ₹{daily_budget}/day for {days_left} days\n• Cut {top_cat} spending by 15% → save ₹{spending.get(top_cat,0)*0.15:,.0f}\n\n📌 Best student hacks:\n1. Cook 3x/week → saves ₹800-1500/month\n2. Walk <2km distances → saves ₹500/month\n3. Always ask for student discount\n4. 24-hour rule before any purchase >₹500{goal_str}", 'type': 'tip'}

    # DAILY BUDGET
    if 'daily' in q or 'per day' in q or 'today' in q:
        return {'text': f"📅 **Your Daily Budget:**\n\n• Remaining: ₹{remaining:,.0f}\n• Days left: {days_left}\n• **Daily allowance: ₹{daily_budget}**\n\n{'🚨 Very tight! Only essentials.' if daily_budget < 200 else '⚠️ Careful spending needed.' if daily_budget < 400 else '✅ Comfortable. Stay mindful.'}", 'type': 'warn' if daily_budget < 200 else 'info'}

    # CATEGORY TO CUT
    if any(w in q for w in ['cut', 'reduce', 'which category', 'where to']):
        sorted_cats = sorted([(c, spending[c]) for c in spending if spending[c] > 0], key=lambda x: -x[1])
        if not sorted_cats:
            return {'text': "No expenses found yet! Add some expenses first.", 'type': 'info'}
        lines = [f"{i+1}. {CAT_ICONS.get(c,'')} **{c}** — ₹{v:,.0f}{f' ⚠️ ₹{v-budgets.get(c,0):,.0f} over!' if budgets.get(c,0) and v > budgets[c] else ''}" for i, (c, v) in enumerate(sorted_cats[:3])]
        return {'text': f"✂️ **Categories to Review:**\n\n" + '\n'.join(lines) + f"\n\n💡 Cut **{sorted_cats[0][0]}** by 20% → save ₹{sorted_cats[0][1]*0.2:,.0f} this month!", 'type': 'tip'}

    # 50/30/20 RULE
    if '50' in q or '30/20' in q or 'rule' in q:
        return {'text': f"📐 **50/30/20 Rule for ₹{income:,.0f}/month:**\n\n• 🏠 **50% Needs** → ₹{income*0.5:,.0f} (food, transport, utilities)\n• 🎮 **30% Wants** → ₹{income*0.3:,.0f} (entertainment, shopping)\n• 💰 **20% Savings** → ₹{income*0.2:,.0f} (goals, emergency fund)\n\nYou've spent {spent_pct}% this month. {'⚠️ Consider trimming wants!' if spent_pct > 80 else '✅ On track!'}", 'type': 'info'}

    # GOALS
    if 'goal' in q:
        if not goals:
            return {'text': "🏆 No savings goals yet!\n\nGo to Goals and add something to save for — laptop, trip, phone, emergency fund.\n\nHaving a goal increases saving motivation by 3x!", 'type': 'info'}
        g = goals[0]
        needed   = g['target'] - g['saved']
        months   = round(needed / (income * 0.2), 1) if income > 0 else '?'
        return {'text': f"🏆 **{g['name']}**\n\nSaved: ₹{g['saved']:,.0f} / ₹{g['target']:,.0f}\nNeeded: ₹{needed:,.0f}\n\nAt 20% savings (₹{income*0.2:,.0f}/mo) → **{months} months** to reach it!\n\n💡 Tip: Set aside money at month START, not end.", 'type': 'tip'}

    # BUDGET TIPS
    if any(w in q for w in ['tip', 'trick', 'advice', 'budget', 'strategy', 'hack']):
        return {'text': "🧠 **Top Budget Tricks for Students:**\n\n1. 🍱 Meal prep Sunday — saves ₹800-1500/month\n2. 📱 Log every expense immediately\n3. 🚶 Walk <2km, save ₹500+/month\n4. 📚 Use library & PDF drives for books\n5. 🎫 Always ask for student discount\n6. 💳 No EMI/credit — if can't pay cash, can't afford it\n7. 🎯 24-hour rule for purchases >₹500\n8. 📦 Bulk buy with hostelmates", 'type': 'tip'}

    # SUMMARY
    if any(w in q for w in ['summary', 'overview', 'status', 'how am i', 'situation']):
        return {'text': f"📊 **{date.today().strftime('%B %Y')} Summary for {name}:**\n\n💰 Income: ₹{income:,.0f}\n💸 Spent: ₹{total_spent:,.0f} ({spent_pct}%)\n🏦 Remaining: ₹{remaining:,.0f}\n📅 Days left: {days_left}\n📈 Daily budget: ₹{daily_budget}\n\n{'⚠️ Over budget in: ' + ', '.join(over_budget) if over_budget else '✅ All categories within budget!'}", 'type': 'warn' if over_budget else 'tip'}

    # GREETING
    if any(w in q for w in ['hi', 'hello', 'hey', 'hii', 'helo']):
        return {'text': f"👋 Hi {name}! I'm FinAI, your smart budget advisor.\n\nThis month: Spent ₹{total_spent:,.0f} ({spent_pct}% of ₹{income:,.0f}). ₹{remaining:,.0f} left for {days_left} days.\n\nAsk me:\n• 'Am I overspending?'\n• 'How to save more?'\n• 'Warn me about my spending'\n• 'Budget tips'", 'type': 'info'}

    # DEFAULT
    return {'text': f"🤖 Here's your current financial snapshot:\n\n• Spent: ₹{total_spent:,.0f} ({spent_pct}% of income)\n• Remaining: ₹{remaining:,.0f} for {days_left} days\n• Daily budget: ₹{daily_budget}\n{'• ⚠️ Over budget in: ' + ', '.join(over_budget) if over_budget else ''}\n\nTry: 'Warn me', 'Budget tips', 'How to save more?', 'Which category to cut?'", 'type': 'info'}

def build_ai_context(uid):
    month = current_month()
    expenses = list(expenses_col.find({'user_id': uid, 'date': {'$regex': f'^{month}'}}))
    budgets_list = list(budgets_col.find({'user_id': uid}))
    goals_list   = list(goals_col.find({'user_id': uid}))
    profile      = profile_col.find_one({'user_id': uid}) or {}

    spending = defaultdict(float)
    for e in expenses:
        spending[e['category']] += e['amount']

    income = float(profile.get('monthly_income', 0))
    total_spent = sum(spending.values())
    remaining = income - total_spent
    today = date.today()
    days_left = (date(today.year, today.month % 12 + 1, 1) - today).days if today.month < 12 else (date(today.year + 1, 1, 1) - today).days

    return {
        'spending': dict(spending),
        'total_spent': round(total_spent, 2),
        'income': income,
        'remaining': round(remaining, 2),
        'days_left': days_left,
        'budgets': {b['category']: b['monthly_limit'] for b in budgets_list},
        'goals': [{'name': g['name'], 'target': g['target'], 'saved': g['saved']} for g in goals_list],
        'name': profile.get('name', 'Student'),
    }

# ─── Auth Routes ──────────────────────────────────────────────────────────────
@app.route('/')
def root():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/app')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('index.html')

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    name     = data.get('name', '').strip()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')
    college  = data.get('college', '').strip()
    income   = float(data.get('income', 0))

    if not name or not email or not password:
        return jsonify({'error': 'Name, email and password are required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if users_col.find_one({'email': email}):
        return jsonify({'error': 'Email already registered. Please login.'}), 409

    user_doc = {
        'name': name, 'email': email,
        'password': generate_password_hash(password),
        'college': college, 'created_at': datetime.utcnow().isoformat()
    }
    result = users_col.insert_one(user_doc)
    uid = str(result.inserted_id)

    # Create profile
    profile_col.insert_one({
        'user_id': uid, 'type': 'main', 'name': name,
        'email': email, 'college': college,
        'monthly_income': income, 'currency': '₹',
        'year': data.get('year', '1st Year')
    })

    session['user_id'] = uid
    session['user_name'] = name
    return jsonify({'success': True, 'name': name})

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')
    user = users_col.find_one({'email': email})
    if not user or not check_password_hash(user['password'], password):
        return jsonify({'error': 'Invalid email or password'}), 401
    session['user_id']   = str(user['_id'])
    session['user_name'] = user['name']
    return jsonify({'success': True, 'name': user['name']})

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/auth/me', methods=['GET'])
def me():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    return jsonify({'user_id': session['user_id'], 'name': session.get('user_name')})

# ─── Expenses ─────────────────────────────────────────────────────────────────
@app.route('/api/expenses', methods=['GET'])
@login_required
def get_expenses():
    month    = request.args.get('month')
    category = request.args.get('category')
    query    = {'user_id': current_user_id()}
    if month:
        query['date'] = {'$regex': f'^{month}'}
    if category and category != 'All':
        query['category'] = category
    docs = list(expenses_col.find(query).sort('date', -1))
    return jsonify([serialize(d) for d in docs])

@app.route('/api/expenses', methods=['POST'])
@login_required
def add_expense():
    data        = request.json
    amount      = float(data.get('amount', 0))
    description = data.get('description', '').strip()
    date_str    = data.get('date', date.today().isoformat())
    category    = data.get('category', 'Other').strip()
    tags        = data.get('tags', [])
    if amount <= 0 or not description:
        return jsonify({'error': 'Amount and description required'}), 400
    doc = {
        'user_id': current_user_id(), 'amount': amount,
        'category': category, 'description': description,
        'date': date_str, 'tags': tags,
        'created_at': datetime.utcnow().isoformat()
    }
    result = expenses_col.insert_one(doc)
    doc['_id'] = str(result.inserted_id)
    doc['id']  = doc['_id']
    return jsonify({'success': True, 'expense': doc})

@app.route('/api/expenses/<expense_id>', methods=['DELETE'])
@login_required
def delete_expense(expense_id):
    try:
        expenses_col.delete_one({'_id': ObjectId(expense_id), 'user_id': current_user_id()})
        return jsonify({'success': True})
    except InvalidId:
        return jsonify({'error': 'Invalid ID'}), 400

@app.route('/api/expenses/<expense_id>', methods=['PUT'])
@login_required
def update_expense(expense_id):
    try:
        data   = request.json
        update = {}
        for f in ['amount', 'category', 'description', 'date', 'tags']:
            if f in data:
                update[f] = float(data[f]) if f == 'amount' else data[f]
        expenses_col.update_one({'_id': ObjectId(expense_id), 'user_id': current_user_id()}, {'$set': update})
        doc = expenses_col.find_one({'_id': ObjectId(expense_id)})
        return jsonify({'success': True, 'expense': serialize(doc)})
    except InvalidId:
        return jsonify({'error': 'Invalid ID'}), 400

# ─── Budgets ──────────────────────────────────────────────────────────────────
@app.route('/api/budgets', methods=['GET'])
@login_required
def get_budgets():
    docs = list(budgets_col.find({'user_id': current_user_id()}))
    return jsonify([serialize(d) for d in docs])

@app.route('/api/budgets', methods=['POST'])
@login_required
def set_budget():
    data     = request.json
    category = data.get('category')
    limit    = float(data.get('limit', 0))
    if not category or limit < 0:
        return jsonify({'error': 'Invalid budget data'}), 400
    budgets_col.update_one(
        {'user_id': current_user_id(), 'category': category},
        {'$set': {'user_id': current_user_id(), 'category': category, 'monthly_limit': limit, 'updated_at': datetime.utcnow().isoformat()}},
        upsert=True
    )
    doc = budgets_col.find_one({'user_id': current_user_id(), 'category': category})
    return jsonify({'success': True, 'budget': serialize(doc)})

@app.route('/api/budgets/bulk', methods=['POST'])
@login_required
def set_budgets_bulk():
    data = request.json  # {category: limit, ...}
    uid  = current_user_id()
    for category, limit in data.items():
        budgets_col.update_one(
            {'user_id': uid, 'category': category},
            {'$set': {'user_id': uid, 'category': category, 'monthly_limit': float(limit), 'updated_at': datetime.utcnow().isoformat()}},
            upsert=True
        )
    return jsonify({'success': True})

@app.route('/api/budgets/<budget_id>', methods=['DELETE'])
@login_required
def delete_budget(budget_id):
    try:
        budgets_col.delete_one({'_id': ObjectId(budget_id), 'user_id': current_user_id()})
        return jsonify({'success': True})
    except InvalidId:
        return jsonify({'error': 'Invalid ID'}), 400

# ─── Goals ────────────────────────────────────────────────────────────────────
@app.route('/api/goals', methods=['GET'])
@login_required
def get_goals():
    docs = list(goals_col.find({'user_id': current_user_id()}))
    return jsonify([serialize(d) for d in docs])

@app.route('/api/goals', methods=['POST'])
@login_required
def add_goal():
    data = request.json
    doc  = {
        'user_id': current_user_id(),
        'name': data.get('name', '').strip(),
        'target': float(data.get('target', 0)),
        'saved': float(data.get('saved', 0)),
        'deadline': data.get('deadline', ''),
        'icon': data.get('icon', '🎯'),
        'created_at': datetime.utcnow().isoformat()
    }
    if not doc['name'] or doc['target'] <= 0:
        return jsonify({'error': 'Invalid goal data'}), 400
    result = goals_col.insert_one(doc)
    doc['_id'] = str(result.inserted_id)
    doc['id']  = doc['_id']
    return jsonify({'success': True, 'goal': doc})

@app.route('/api/goals/<goal_id>', methods=['PUT'])
@login_required
def update_goal(goal_id):
    try:
        data   = request.json
        update = {}
        for f in ['name', 'target', 'saved', 'deadline', 'icon']:
            if f in data:
                update[f] = float(data[f]) if f in ['target', 'saved'] else data[f]
        goals_col.update_one({'_id': ObjectId(goal_id), 'user_id': current_user_id()}, {'$set': update})
        doc = goals_col.find_one({'_id': ObjectId(goal_id)})
        return jsonify({'success': True, 'goal': serialize(doc)})
    except InvalidId:
        return jsonify({'error': 'Invalid ID'}), 400

@app.route('/api/goals/<goal_id>', methods=['DELETE'])
@login_required
def delete_goal(goal_id):
    try:
        goals_col.delete_one({'_id': ObjectId(goal_id), 'user_id': current_user_id()})
        return jsonify({'success': True})
    except InvalidId:
        return jsonify({'error': 'Invalid ID'}), 400

# ─── Profile ──────────────────────────────────────────────────────────────────
@app.route('/api/profile', methods=['GET'])
@login_required
def get_profile():
    doc = profile_col.find_one({'user_id': current_user_id()})
    if not doc:
        doc = {'user_id': current_user_id(), 'type': 'main', 'name': 'Student', 'monthly_income': 0, 'college': '', 'currency': '₹'}
        profile_col.insert_one(doc)
        doc = profile_col.find_one({'user_id': current_user_id()})
    return jsonify(serialize(doc))

@app.route('/api/profile', methods=['PUT'])
@login_required
def update_profile():
    data   = request.json
    update = {}
    for f in ['name', 'monthly_income', 'college', 'currency', 'year']:
        if f in data:
            update[f] = float(data[f]) if f == 'monthly_income' else data[f]
    profile_col.update_one({'user_id': current_user_id()}, {'$set': update}, upsert=True)
    doc = profile_col.find_one({'user_id': current_user_id()})
    return jsonify({'success': True, 'profile': serialize(doc)})

# ─── Analytics ────────────────────────────────────────────────────────────────
@app.route('/api/analytics', methods=['GET'])
@login_required
def get_analytics():
    month  = request.args.get('month', current_month())
    uid    = current_user_id()

    pipeline_cat = [
        {'$match': {'user_id': uid, 'date': {'$regex': f'^{month}'}}},
        {'$group': {'_id': '$category', 'total': {'$sum': '$amount'}, 'count': {'$sum': 1}}}
    ]
    cat_data   = list(expenses_col.aggregate(pipeline_cat))
    by_cat     = {d['_id']: {'total': round(d['total'], 2), 'count': d['count']} for d in cat_data}
    month_total = sum(d['total'] for d in cat_data)

    thirty_ago = (date.today() - timedelta(days=29)).isoformat()
    daily_data = list(expenses_col.aggregate([
        {'$match': {'user_id': uid, 'date': {'$gte': thirty_ago}}},
        {'$group': {'_id': '$date', 'total': {'$sum': '$amount'}}},
        {'$sort': {'_id': 1}}
    ]))

    months = []
    for i in range(5, -1, -1):
        d = date.today().replace(day=1) - timedelta(days=i * 28)
        months.append(d.strftime('%Y-%m'))

    monthly_trend = []
    for m in months:
        res = list(expenses_col.aggregate([
            {'$match': {'user_id': uid, 'date': {'$regex': f'^{m}'}}},
            {'$group': {'_id': None, 'total': {'$sum': '$amount'}}}
        ]))
        monthly_trend.append({'month': m, 'total': round(res[0]['total'], 2) if res else 0})

    total_res   = list(expenses_col.aggregate([{'$match': {'user_id': uid}}, {'$group': {'_id': None, 'total': {'$sum': '$amount'}, 'count': {'$sum': 1}}}]))
    total_all   = round(total_res[0]['total'], 2) if total_res else 0
    total_count = total_res[0]['count'] if total_res else 0

    return jsonify({
        'by_category': by_cat, 'daily': [{'date': d['_id'], 'total': round(d['total'], 2)} for d in daily_data],
        'monthly_trend': monthly_trend, 'total_all': total_all,
        'total_count': total_count, 'total_month': round(month_total, 2),
    })

# ─── Forecast ─────────────────────────────────────────────────────────────────
@app.route('/api/forecast', methods=['GET'])
@login_required
def get_forecast():
    month     = current_month()
    uid       = current_user_id()
    today_day = date.today().day
    days_in   = 30
    pipeline  = [
        {'$match': {'user_id': uid, 'date': {'$regex': f'^{month}'}}},
        {'$group': {'_id': '$category', 'total': {'$sum': '$amount'}}}
    ]
    current_spending = {r['_id']: round(r['total'], 2) for r in expenses_col.aggregate(pipeline)}
    total_so_far     = sum(current_spending.values())
    daily_rate       = total_so_far / today_day if today_day > 0 else 0
    days_left        = days_in - today_day
    projected        = round(total_so_far + (daily_rate * days_left), 2)
    budgets          = {b['category']: b['monthly_limit'] for b in budgets_col.find({'user_id': uid})}
    total_budget     = sum(budgets.values())
    return jsonify({
        'current_total': total_so_far, 'projected_total': projected,
        'daily_avg': round(daily_rate, 2), 'days_elapsed': today_day,
        'days_remaining': days_left, 'total_budget': total_budget,
        'on_track': projected <= total_budget if total_budget > 0 else None,
        'by_category': current_spending
    })

# ─── AI Chat ──────────────────────────────────────────────────────────────────
@app.route('/api/chat', methods=['POST'])
@login_required
def chat():
    question = request.json.get('message', '').strip()
    if not question:
        return jsonify({'error': 'No message'}), 400
    ctx = build_ai_context(current_user_id())
    res = free_ai_response(question, ctx)
    return jsonify({'reply': res['text'], 'type': res['type']})

# ─── AI Insights ──────────────────────────────────────────────────────────────
@app.route('/api/insights', methods=['GET'])
@login_required
def get_insights():
    ctx         = build_ai_context(current_user_id())
    spending    = ctx['spending']
    total_spent = ctx['total_spent']
    income      = ctx['income']
    remaining   = ctx['remaining']
    days_left   = ctx['days_left']
    budgets     = ctx['budgets']
    goals       = ctx['goals']
    name        = ctx['name']
    spent_pct   = round(total_spent / income * 100, 1) if income > 0 else 0
    over_budget = [c for c in CATEGORIES if spending.get(c, 0) > budgets.get(c, 0) > 0]
    top_cat     = max(spending, key=spending.get) if spending else None
    daily       = round(remaining / days_left, 0) if days_left > 0 and remaining > 0 else 0

    insights = []

    if not income:
        insights.append({'title': 'Set Your Income', 'message': 'Go to Profile and enter your monthly income to get personalized insights.', 'type': 'info', 'icon': '⚙️', 'priority': 1})
        return jsonify(insights)

    if not spending:
        insights.append({'title': 'Start Tracking!', 'message': 'Add your first expense to unlock personalized AI insights.', 'type': 'info', 'icon': '🚀', 'priority': 1})
        return jsonify(insights)

    # Spending status
    if total_spent > income:
        insights.append({'title': 'Budget Exceeded!', 'message': f"You've spent ₹{total_spent:,.0f} — ₹{total_spent-income:,.0f} over your ₹{income:,.0f} income. Cut non-essentials immediately.", 'type': 'warning', 'icon': '🚨', 'priority': 1})
    elif total_spent > income * 0.85:
        insights.append({'title': 'Approaching Limit', 'message': f"Used {spent_pct}% of income. Only ₹{remaining:,.0f} left for {days_left} days — ₹{daily}/day.", 'type': 'warning', 'icon': '⚠️', 'priority': 1})
    else:
        insights.append({'title': 'Spending On Track', 'message': f"You've spent {spent_pct}% of income. ₹{remaining:,.0f} remains with {days_left} days left — great job!", 'type': 'good', 'icon': '✅', 'priority': 1})

    # Top spender
    if top_cat:
        insights.append({'title': f'Top Category: {top_cat}', 'message': f"Your biggest spend is {CAT_ICONS.get(top_cat,'')} {top_cat} at ₹{spending[top_cat]:,.0f}. {'Consider reducing.' if spending[top_cat] > income * 0.3 else 'Looks reasonable.'}", 'type': 'info', 'icon': '📊', 'priority': 2})

    # Over-budget alerts
    for cat in over_budget:
        insights.append({'title': f'{cat} Over Budget', 'message': f"You've exceeded your {cat} budget by ₹{spending[cat]-budgets[cat]:,.0f}. Spent ₹{spending[cat]:,.0f} vs limit ₹{budgets[cat]:,.0f}.", 'type': 'warning', 'icon': '🔴', 'priority': 1})

    # Savings
    insights.append({'title': '20% Savings Target', 'message': f"Save ₹{income*0.2:,.0f}/month (20% of ₹{income:,.0f}). {'You are on track!' if remaining > income * 0.2 else 'Try cutting some expenses to hit this target.'}", 'type': 'info' if remaining > income * 0.2 else 'warning', 'icon': '💰', 'priority': 3})

    # Goals
    if not goals:
        insights.append({'title': 'No Savings Goals', 'message': 'Set a savings goal in the Goals tab! Having a target increases motivation by 3x.', 'type': 'warning', 'icon': '🏆', 'priority': 4})
    else:
        g = goals[0]
        insights.append({'title': f"Goal: {g['name']}", 'message': f"₹{g['saved']:,.0f} saved of ₹{g['target']:,.0f} target. {round((g['saved']/g['target'])*100, 1)}% complete!", 'type': 'good', 'icon': '🎯', 'priority': 4})

    # Daily limit
    insights.append({'title': 'Daily Allowance', 'message': f"₹{daily}/day for the next {days_left} days. {'Very tight — essentials only.' if daily < 200 else 'Spend mindfully each day.'}", 'type': 'warning' if daily < 200 else 'info', 'icon': '📅', 'priority': 5})

    insights.sort(key=lambda x: x.get('priority', 6))
    return jsonify(insights[:8])

# ─── Run ──────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
if __name__ == '__main__':
    print("🚀 FinAI — Smart Expense & Financial Planner for Students")
    print("📦 MongoDB:", MONGO_URI)
    print("🌐 Visit: http://localhost:5000")
    app.run(debug=True, port=5000)
    
