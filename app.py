from flask import Flask, render_template, request, redirect, url_for, session, flash
import os
from database import init_db, get_db
from predict import predict_signature
app = Flask(__name__)
app.secret_key = "12345"
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
init_db()

@app.route('/')
def home():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            return redirect(url_for('login'))
        except:
            return redirect(url_for('register'))
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
        conn.close()
        if user:
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'])

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        file = request.files['signature']
        # Camera la edutha file empty ah irundha, vera file ah edu
        if file.filename == '' and 'signature_camera' in request.files:
            file = request.files['signature_camera']
        if file.filename == '':
            return redirect(url_for('verify'))
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        result, confidence = predict_signature(filepath)
        
        # ITHU THAAN HISTORY SAVE PANRA CODE!
        conn = get_db()
        conn.execute("INSERT INTO history (username, filename, result, confidence) VALUES (?, ?, ?, ?)",
                     (session['username'], file.filename, result, str(confidence)))
        conn.commit()
        conn.close()
        
        return render_template('verify.html', result=result, confidence=confidence, filename=file.filename)
    return render_template('verify.html')

@app.route('/history')
def history():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    rows = conn.execute("SELECT * FROM history WHERE username=? ORDER BY id DESC", (session['username'],)).fetchall()
    conn.close()
    return render_template('history.html', history=rows)

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

app.run(host='0.0.0.0', port=5000, debug=True)