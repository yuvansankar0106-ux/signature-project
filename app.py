from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, send_from_directory, Response
import os
import threading
import base64
import csv
from database import init_db, get_db
from predict import predict_signature
from fpdf import FPDF
import io
import datetime
import qrcode

app = Flask(__name__)
app.secret_key = "12345"
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
threading.Thread(target=init_db, daemon=True).start()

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
        try:
            conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo TEXT")
            conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS blocked INTEGER DEFAULT 0")
            conn.commit()
        except:
            conn.rollback()
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
        if user:
            blocked = conn.execute("SELECT COALESCE(blocked,0) FROM users WHERE username=?", (username,)).fetchone()[0]
            if blocked:
                conn.close()
                return "<h2 style='font-family:Arial;text-align:center;margin-top:80px;'>🚫 Your account is blocked by Admin!</h2><p style='font-family:Arial;text-align:center;'><a href='/login'>Back to Login</a></p>"
            ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
            now = datetime.datetime.now(ist).strftime('%d-%m-%Y %I:%M %p')
            conn.execute("UPDATE users SET last_login=? WHERE username=?", (now, username))
            conn.commit()
            conn.close()
            session['username'] = username
            session['last_login'] = user[3] if len(user) > 3 and user[3] else 'First time login'
            if username == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('dashboard'))
        else:
            conn.close()
            return redirect(url_for('login'))
    return render_template('login.html')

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
    return render_template('dashboard.html', username=session['username'], total=total, genuine=genuine, forgery=forgery, other=other, rows=rows, last_login=session.get('last_login', ''))

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'username' not in session:
        return redirect(url_for('login'))
    message = None
    conn = get_db()
    if request.method == 'POST':
        old_password = request.form['old_password']
        new_password = request.form['new_password']
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (session['username'], old_password)).fetchone()
        if user:
            conn.execute("UPDATE users SET password=? WHERE username=?", (new_password, session['username']))
            conn.commit()
            message = "✅ Password changed successfully!"
        else:
            message = "❌ Old password is wrong!"
    total = conn.execute("SELECT COUNT(*) FROM history WHERE username=?", (session['username'],)).fetchone()[0]
    genuine = conn.execute("SELECT COUNT(*) FROM history WHERE username=? AND result LIKE '%Genuine%'", (session['username'],)).fetchone()[0]
    forgery = conn.execute("SELECT COUNT(*) FROM history WHERE username=? AND result LIKE '%Forgery%'", (session['username'],)).fetchone()[0]
    conn.close()
    return render_template('profile.html', username=session['username'], total=total, genuine=genuine, forgery=forgery, message=message)

@app.route('/upload_photo', methods=['POST'])
def upload_photo():
    if 'username' not in session:
        return redirect(url_for('login'))
    file = request.files.get('photo')
    if file and file.filename != '':
        photo_data = base64.b64encode(file.read()).decode('utf-8')
        conn = get_db()
        try:
            conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo TEXT")
            conn.commit()
        except:
            conn.rollback()
        conn.execute("UPDATE users SET photo=? WHERE username=?", (photo_data, session['username']))
        conn.commit()
        conn.close()
    return redirect(url_for('profile'))

@app.route('/profile_photo/<username>')
def profile_photo(username):
    conn = get_db()
    try:
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo TEXT")
        conn.commit()
    except:
        conn.rollback()
    user = conn.execute("SELECT photo FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    if user and user[0]:
        return Response(base64.b64decode(user[0]), mimetype='image/jpeg')
    return '', 404

@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    if 'username' not in session:
        return redirect(url_for('login'))
    message = None
    if request.method == 'POST':
        rating = request.form['rating']
        feedback_message = request.form['message']
        ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        now = datetime.datetime.now(ist).strftime('%d-%m-%Y %I:%M %p')
        conn = get_db()
        conn.execute("CREATE TABLE IF NOT EXISTS feedback (id SERIAL PRIMARY KEY, username TEXT, rating INTEGER, message TEXT, date TEXT)")
        conn.execute("INSERT INTO feedback (username, rating, message, date) VALUES (?, ?, ?, ?)", (session['username'], rating, feedback_message, now))
        conn.commit()
        conn.close()
        message = "✅ Thank you! Your feedback submitted successfully!"
    return render_template('feedback.html', username=session['username'], message=message)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 'username' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        file = request.files.get('signature')
        if (file is None or file.filename == '') and 'signature_camera' in request.files:
            file = request.files['signature_camera']
        if file is None or file.filename == '':
            return redirect(url_for('verify'))
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        references = []
        for field in ['reference', 'reference2', 'reference3']:
            ref_file = request.files.get(field)
            if ref_file is not None and ref_file.filename != '':
                ref_name = 'ref_' + ref_file.filename
                ref_path = os.path.join(app.config['UPLOAD_FOLDER'], ref_name)
                ref_file.save(ref_path)
                references.append((ref_path, url_for('uploaded_file', filename=ref_name)))
        if not references:
            references = [('reference.jpg', url_for('reference_image'))]
        best_result, best_confidence, best_ref_url = "Forgery", 0, references[0][1]
        for ref_path, ref_url in references:
            result, confidence = predict_signature(filepath, ref_path)
            print("Reference:", ref_path, "Score:", confidence)
            if confidence > best_confidence:
                best_result, best_confidence, best_ref_url = result, confidence, ref_url
        result, confidence = best_result, best_confidence
        conn = get_db()
        conn.execute("INSERT INTO history (username, filename, result, confidence) VALUES (?, ?, ?, ?)",
                     (session['username'], file.filename, result, str(confidence)))
        conn.commit()
        conn.close()
        test_url = url_for('uploaded_file', filename=file.filename)
        return render_template('verify.html', result=result, confidence=confidence, filename=file.filename, test_url=test_url, ref_url=best_ref_url, ref_count=len(references))
    return render_template('verify.html')

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/reference_image')
def reference_image():
    return send_file('reference.jpg')

@app.route('/history')
def history():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    rows = conn.execute("SELECT * FROM history WHERE username=? ORDER BY id DESC", (session['username'],)).fetchall()
    conn.close()
    return render_template('history.html', history=rows)

@app.route('/export_history')
def export_history():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    rows = conn.execute("SELECT * FROM history WHERE username=? ORDER BY id DESC", (session['username'],)).fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Username', 'Filename', 'Result', 'Confidence', 'Date'])
    for r in rows:
        writer.writerow([r[0], r[1], r[2], r[3], r[4], r[5] if len(r) > 5 else ''])
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment; filename=history.csv'})

@app.route('/delete_history/<int:history_id>', methods=['POST'])
def delete_history(history_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("DELETE FROM history WHERE id=? AND username=?", (history_id, session['username']))
    conn.commit()
    conn.close()
    return redirect(url_for('history'))

@app.route('/clear_history', methods=['POST'])
def clear_history():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("DELETE FROM history WHERE username=?", (session['username'],))
    conn.commit()
    conn.close()
    return redirect(url_for('history'))

@app.route('/admin')
def admin():
    if 'username' not in session or session['username'] != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    try:
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo TEXT")
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS blocked INTEGER DEFAULT 0")
        conn.commit()
    except:
        conn.rollback()
    users = conn.execute("SELECT id, username, password, last_login, photo, COALESCE(blocked,0) FROM users").fetchall()
    total = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
    history_all = conn.execute("SELECT * FROM history ORDER BY id DESC").fetchall()
    conn.execute("CREATE TABLE IF NOT EXISTS feedback (id SERIAL PRIMARY KEY, username TEXT, rating INTEGER, message TEXT, date TEXT)")
    feedbacks = conn.execute("SELECT * FROM feedback ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('admin.html', users=users, total=total, history_all=history_all, feedbacks=feedbacks)

@app.route('/download_report')
def download_report():
    result = request.args.get('result', 'Unknown')
    confidence = request.args.get('confidence', '0')
    username = session.get('username', 'Guest')
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    date_now = datetime.datetime.now(ist).strftime('%d-%m-%Y %I:%M %p')
    is_genuine = "Genuine" in result
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(21, 101, 192)
    pdf.rect(0, 0, 210, 38, 'F')
    pdf.set_y(8)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 22)
    pdf.cell(0, 12, "Signature Verify", ln=True, align="C")
    pdf.set_font("Arial", "", 12)
    pdf.cell(0, 8, "Signature Verification Report", ln=True, align="C")
    pdf.ln(18)
    rows = [("Username", username), ("Date & Time", date_now), ("Result", result), ("Confidence", f"{confidence}%")]
    for label, value in rows:
        pdf.set_x(20)
        pdf.set_fill_color(227, 242, 253)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", "B", 12)
        pdf.cell(50, 12, "  " + label, border=1, fill=True)
        if label in ("Result", "Confidence"):
            if is_genuine:
                pdf.set_fill_color(232, 245, 233)
                pdf.set_text_color(46, 125, 50)
            else:
                pdf.set_fill_color(255, 235, 238)
                pdf.set_text_color(198, 40, 40)
            pdf.cell(120, 12, "  " + value, border=1, ln=True, fill=True)
        else:
            pdf.set_font("Arial", "", 12)
            pdf.cell(120, 12, "  " + value, border=1, ln=True)
    pdf.ln(10)
    pdf.set_x(20)
    if is_genuine:
        pdf.set_fill_color(232, 245, 233)
        pdf.set_text_color(46, 125, 50)
        conclusion = "This signature matches the reference signature.\nStatus: Approved for Official Use."
    else:
        pdf.set_fill_color(255, 235, 238)
        pdf.set_text_color(198, 40, 40)
        conclusion = "This signature does NOT match the reference.\nStatus: Needs Manual Verification."
    pdf.set_font("Arial", "B", 13)
    pdf.cell(170, 10, "  Conclusion", ln=True, fill=True)
    pdf.set_x(20)
    pdf.set_font("Arial", "", 12)
    pdf.multi_cell(170, 9, conclusion, fill=True)
    pdf.ln(10)
    qr_text = f"Signature Verification Report\nUser: {username}\nResult: {result}\nConfidence: {confidence}%\nDate: {date_now}"
    qr_path = os.path.join(app.config['UPLOAD_FOLDER'], 'qr_report.png')
    qrcode.make(qr_text).save(qr_path)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "Scan QR Code to Verify Report", ln=True, align="C")
    pdf.image(qr_path, x=80, w=50, h=50)
    pdf.ln(55)
    pdf.set_draw_color(21, 101, 192)
    pdf.line(20, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(4)
    pdf.set_font("Arial", "I", 11)
    pdf.cell(0, 8, "Generated by Signature Verification System", ln=True, align="C")
    pdf.cell(0, 8, "For Official Use Only", ln=True, align="C")
    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="signature_report.pdf", mimetype="application/pdf")

@app.route('/reset-admin-yuva')
def reset_admin():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username='admin'").fetchone()
    if user:
        conn.execute("UPDATE users SET password='admin123' WHERE username='admin'")
    else:
        conn.execute("INSERT INTO users (username, password) VALUES ('admin', 'admin123')")
    conn.commit()
    conn.close()
    return redirect(url_for('login'))

@app.route('/delete_user/<username>', methods=['POST'])
def delete_user(username):
    if 'username' not in session or session['username'] != 'admin':
        return redirect(url_for('login'))
    if username != 'admin':
        conn = get_db()
        conn.execute("DELETE FROM history WHERE username=?", (username,))
        conn.execute("DELETE FROM feedback WHERE username=?", (username,))
        conn.execute("DELETE FROM users WHERE username=?", (username,))
        conn.commit()
        conn.close()
    return redirect(url_for('admin'))

@app.route('/block_user/<username>', methods=['POST'])
def block_user(username):
    if 'username' not in session or session['username'] != 'admin':
        return redirect(url_for('login'))
    if username != 'admin':
        conn = get_db()
        conn.execute("UPDATE users SET blocked = CASE WHEN COALESCE(blocked,0)=1 THEN 0 ELSE 1 END WHERE username=?", (username,))
        conn.commit()
        conn.close()
    return redirect(url_for('admin'))

@app.route('/delete_feedback/<int:feedback_id>', methods=['POST'])
def delete_feedback(feedback_id):
    if 'username' not in session or session['username'] != 'admin':
        return redirect(url_for('login'))
    conn = get_db()
    conn.execute("DELETE FROM feedback WHERE id=?", (feedback_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/logout')
def logout():
    session.pop('username', None)
    session.pop('last_login', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)