from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
import os
from database import init_db, get_db
from predict import predict_signature
from fpdf import FPDF
import io
import datetime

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
            if username == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('dashboard'))
        else:
            return redirect(url_for('login'))
    return render_template('login.html')

# --- 3. DASHBOARD GRAPH ---
@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM history WHERE username=?", (session['username'],)).fetchone()[0]
    genuine = conn.execute("SELECT COUNT(*) FROM history WHERE username=? AND result LIKE '%Genuine%'", (session['username'],)).fetchone()[0]
    forgery = conn.execute("SELECT COUNT(*) FROM history WHERE username=? AND result LIKE '%Forgery%'", (session['username'],)).fetchone()[0]
    other = total - genuine - forgery
    rows = conn.execute("SELECT * FROM history WHERE username=? ORDER BY id DESC LIMIT 5", (session['username'],)).fetchall()
    conn.close()
    return render_template('dashboard.html', username=session['username'], total=total, genuine=genuine, forgery=forgery, other=other, rows=rows)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        file = request.files['signature']
        if file.filename == '' and 'signature_camera' in request.files:
            file = request.files['signature_camera']
        if file.filename == '':
            return redirect(url_for('verify'))
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        result, confidence = predict_signature(filepath)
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

@app.route('/admin')
def admin():
    if 'username' not in session or session['username'] != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    users = conn.execute("SELECT * FROM users").fetchall()
    total = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
    history_all = conn.execute("SELECT * FROM history ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('admin.html', users=users, total=total, history_all=history_all)

@app.route('/download_report')
def download_report():
    result = request.args.get('result', 'Unknown')
    confidence = request.args.get('confidence', '0')
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 20)
    pdf.cell(0, 15, "Signature Verification Report", ln=True, align="C")
    pdf.set_font("Arial", "", 12)
    pdf.ln(10)
    pdf.cell(0, 10, f"Date: {datetime.datetime.now().strftime('%d-%m-%Y %H:%M')}", ln=True)
    pdf.cell(0, 10, f"Result: {result}", ln=True)
    pdf.cell(0, 10, f"Confidence Score: {confidence}%", ln=True)
    pdf.ln(10)
    pdf.cell(0, 10, "This report is generated by Signature Verification System", ln=True)
    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="signature_report.pdf", mimetype="application/pdf")

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)