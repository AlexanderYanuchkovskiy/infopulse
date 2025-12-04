from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime
from sql_active import db_act
import hashlib
import os

# Добавляем в начало файла после импортов
DATA_DIR = 'data'
SESSION_DATA = 'session/config.txt'

def get_session():
    with open(SESSION_DATA, 'r') as file:
        ip = file.readline()[1:]
        session = {}
        if ip:
            session['user_id'] = int(file.readline()[:-1])
            session['username'] = file.readline()[:-1]
            session['email'] = file.readline()
        return session

def save_session(session, g_addr=''):
    with open(SESSION_DATA, 'w') as file:
        if g_addr: g_addr = '$' + g_addr
        file.write(g_addr+'\n')
        file.write('\n'.join(map(str, session.values())))

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'

users = []
session = get_session()

@app.route('/', methods=['GET', 'POST'])
def index():
    current_date = datetime.now().strftime("%d.%m.%Y %H:%M")
    db = db_act()
    user_id = session.get('user_id')

    news = []
    if request.method == 'POST':
        search_tag = request.form['query']
        search_tag = search_tag[0].upper() + search_tag[1:]
        news_db = db.get_news_by_tag(search_tag)
        for new in news_db:
            if new[2] == None: htag = ''
            else: htag = new[2]
            news += [{'id': new[0],
                      'title': new[1],
                      'published_at': new[2],
                      'hashtag': htag}]

        if not news:
            flash('Не найдено новостей с этим тегом', 'error')
            return render_template('index.html')
        if not user_id:
            user_id = None
        return render_template('index.html', news=news, current_date=current_date, user_id=user_id)

    if user_id:
        user_data = db.get_user_preferences_and_news(user_id)
        #user_data = db.get_all_news()
        news_bd = user_data
        for new in news_bd:
            if new[3] == None: htag = ''
            else: htag = new[3]
            news += [{'id': new[0],
                      'title': new[1],
                      'published_at': new[2],
                      'hashtag': htag}]

        return render_template('index.html', news=news, current_date=current_date, user_id=user_id, session=session)
    else:
        news_bd = db.get_all_news(1)
        for new in news_bd:
            if new[3] == None:
                htag = ''
            else:
                htag = new[3]
            news += [{'id': new[0],
                      'title': new[1],
                      'published_at': new[2],
                      'hashtag': htag}]

        return render_template('index.html', news=news, current_date=current_date, user_id=None)



@app.route('/register', methods=['GET', 'POST'])
def register():
    db = db_act()
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        password_confirm = request.form['password_confirm']

        if password != password_confirm:
            flash('Пароли не совпадают!', 'error')
            return render_template('register.html')

        if any(user['email'] == email for user in users):
            flash('Пользователь с таким email уже существует!', 'error')
            return render_template('register.html')

        try:
            db.insert_user(username, email, hash_password(password))
        except:
            print('error')

        db.db_commit()
        flash('Регистрация прошла успешно! Теперь вы можете войти.', 'success')
        return redirect(url_for('login'))
    db.db_commit()
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    db = db_act()
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        password = hash_password(password)

        user = db.login(username, password)
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['email'] = user[2]

            addr = request.remote_addr
            save_session(session, addr)

            flash(f'Добро пожаловать, {user[1]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Неверный логин или пароль', 'error')
            return render_template('login.html')

    db.db_commit()
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()

    save_session(session)

    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))

@app.route('/new_<int:news_id>')
def show_news_detail(news_id):
    current_date = datetime.now().strftime("%d.%m.%Y %H:%M")
    user_id = session.get('user_id')

    file_path = os.path.join(DATA_DIR, f'post{news_id}.txt')
    if not os.path.exists(file_path):
        flash(f'Новость с ID {news_id} не найдена', 'error')
        return redirect(url_for('index'))

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        paragraphs = content.strip().split('\n')

        paragraphs_html = ''.join([f'<p>{p.strip()}</p>' for p in paragraphs if p.strip()])

    except Exception as e:
        flash(f'Ошибка при чтении новости: {str(e)}', 'error')
        return redirect(url_for('index'))

    db = db_act()
    if session.keys():
        db.add_news_view(session['user_id'], news_id, current_date)

    db.db_commit()

    return render_template('news_detail.html',
                           news_id=news_id,
                           content=paragraphs_html,
                           current_date=current_date,
                           user_id=user_id)


if __name__ == '__main__':
    app.run(debug=True)