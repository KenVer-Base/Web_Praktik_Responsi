from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
import os
# TAMBAHKAN IMPORT INI UNTUK DECORATOR
from functools import wraps

app = Flask(__name__)

app.secret_key = 'secret123'

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'portfolio_db'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

mysql = MySQL(app)

# =====================================================
# DECORATOR UNTUK KEAMANAN (LOGIN REQUIRED)
# =====================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('loggedin'):
            flash('Anda harus login untuk mengakses halaman ini.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# =====================================================
# ROUTES PUBLIK
# =====================================================
@app.route('/')
def home():
    cur = mysql.connection.cursor()
    cur.execute("SELECT name, bio, photo FROM users LIMIT 1")
    user = cur.fetchone()
    cur.execute("SELECT title, description, image, link FROM projects")
    projects = cur.fetchall()
    cur.execute("SELECT skill_name, level, icon FROM skills")
    skills = cur.fetchall()
    cur.close()
    return render_template('public/layout.html', user=user, projects=projects, skills=skills)

# =====================================================
# ROUTES AUTENTIKASI
# =====================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST' and 'username' in request.form and 'password' in request.form:
        username = request.form['username']
        passwd = request.form['password']
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username = %s AND password = %s", (username, passwd))
        result = cur.fetchone()
        cur.close()
        if result:
            session['loggedin'] = True
            session['id'] = result[0]
            session['username'] = result[1]
            return redirect(url_for('dashboard'))
        else:
            return render_template('admin/login.html', error="Username atau password salah.")
    return render_template('admin/login.html')

@app.route('/logout')
def logout():
    session.pop('loggedin', None)
    session.pop('id', None)
    session.pop('username', None)
    return redirect(url_for('login'))

# =====================================================
# ROUTES PANEL ADMIN
# =====================================================
@app.route('/dashboard')
@login_required
def dashboard():
    if not session.get('loggedin'):
        return redirect(url_for('login'))
    
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, Title FROM projects")
    projects = cur.fetchall()
    cur.execute("SELECT id, skill_name, level FROM skills")
    skills = cur.fetchall()
    cur.close()
    return render_template(
        'admin/dashboard.html', 
        username=session['username'], 
        projects=projects, 
        skills=skills
    )

@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user_id = session['id']
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user_data = cur.fetchone()
    old_photo_filename = user_data[5] if user_data else None

    if request.method == 'POST':
        name = request.form['name']
        bio = request.form['bio']
        photo = request.files['photo']
        current_photo_filename = old_photo_filename

        if photo and photo.filename != '':
            image_filename = photo.filename
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            photo.save(image_path)
            current_photo_filename = image_filename
            if old_photo_filename and old_photo_filename != current_photo_filename:
                try:
                    old_path = os.path.join(app.config['UPLOAD_FOLDER'], old_photo_filename)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                except Exception as e:
                    print(f"Gagal menghapus foto lama: {e}")
        
        cur.execute(
            "UPDATE users SET name=%s, bio=%s, photo=%s WHERE id=%s",
            (name, bio, current_photo_filename, user_id)
        )
        mysql.connection.commit()
        flash('Profil berhasil diperbarui!', 'success')
        return redirect(url_for('dashboard'))

    cur.close()
    return render_template(
        'admin/form_profile.html', 
        user=user_data, 
        username=session['username']
    )

# --- CRUD PROJECT ---
@app.route('/new_project', methods=['GET', 'POST'])
@login_required
def new_project():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        link = request.form['link']
        image = request.files['image']
        image_filename = None
        if image and image.filename != '':
            image_filename = image.filename
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            image.save(image_path)
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO projects (Title, Description, Image, Link) VALUES (%s, %s, %s, %s)",
            (title, description, image_filename, link)
        )
        mysql.connection.commit()
        cur.close()
        flash('Project berhasil ditambahkan!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('admin/form_project.html', username=session['username'])

@app.route('/edit_project/<int:project_id>', methods=['GET', 'POST'])
@login_required
def edit_project(project_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM projects WHERE id = %s", (project_id,))
    project = cur.fetchone()
    old_image_filename = project[3] if project else None

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        link = request.form['link']
        image = request.files['image']
        current_image_filename = old_image_filename

        if image and image.filename != '':
            image_filename = image.filename
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            image.save(image_path)
            current_image_filename = image_filename
            if old_image_filename:
                try:
                    old_path = os.path.join(app.config['UPLOAD_FOLDER'], old_image_filename)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                except Exception as e:
                    print(f"Gagal menghapus gambar lama: {e}")

        cur.execute(
            "UPDATE projects SET Title=%s, Description=%s, Image=%s, Link=%s WHERE id=%s",
            (title, description, current_image_filename, link, project_id)
        )
        mysql.connection.commit()
        cur.close()
        flash('Project berhasil diperbarui!', 'success')
        return redirect(url_for('dashboard'))

    cur.close()
    return render_template(
        'admin/form_edit_project.html', 
        project=project, 
        username=session['username']
    )

@app.route('/delete_project/<int:project_id>')
@login_required
def delete_project(project_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT Image FROM projects WHERE id = %s", (project_id,))
    project_data = cur.fetchone()
    image_filename = project_data[0] if project_data else None
    cur.execute("DELETE FROM projects WHERE id = %s", (project_id,))
    mysql.connection.commit()
    if image_filename:
        try:
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            if os.path.exists(image_path):
                os.remove(image_path)
        except Exception as e:
            flash(f'Gagal menghapus file gambar: {str(e)}', 'error')
    cur.close()
    flash('Proyek berhasil dihapus!', 'success')
    return redirect(url_for('dashboard'))

# --- CRUD SKILL ---
@app.route('/new_skill', methods=['GET', 'POST'])
@login_required
def new_skill():
    if request.method == 'POST':
        skill_name = request.form['skill_name']
        level = request.form['level']
        icon_file = request.files['icon']
        icon_filename = None
        if icon_file and icon_file.filename != '':
            icon_filename = icon_file.filename
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], icon_filename)
            icon_file.save(image_path)
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO skills (skill_name, level, icon) VALUES (%s, %s, %s)",
            (skill_name, level, icon_filename)
        )
        mysql.connection.commit()
        cur.close()
        flash('Skill baru berhasil ditambahkan!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('admin/form_skill.html', username=session['username'])

@app.route('/edit_skill/<int:skill_id>', methods=['GET', 'POST'])
@login_required
def edit_skill(skill_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM skills WHERE id = %s", (skill_id,))
    skill = cur.fetchone()
    old_icon_filename = skill[3] if skill else None

    if request.method == 'POST':
        skill_name = request.form['skill_name']
        level = request.form['level']
        icon_file = request.files['icon']
        current_icon_filename = old_icon_filename

        if icon_file and icon_file.filename != '':
            icon_filename = icon_file.filename
            icon_path = os.path.join(app.config['UPLOAD_FOLDER'], icon_filename)
            icon_file.save(icon_path)
            current_icon_filename = icon_filename
            if old_icon_filename:
                try:
                    old_path = os.path.join(app.config['UPLOAD_FOLDER'], old_icon_filename)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                except Exception as e:
                    print(f"Gagal menghapus ikon lama: {e}")

        cur.execute(
            "UPDATE skills SET skill_name=%s, level=%s, icon=%s WHERE id=%s",
            (skill_name, level, current_icon_filename, skill_id)
        )
        mysql.connection.commit()
        cur.close()
        flash('Skill berhasil diperbarui!', 'success')
        return redirect(url_for('dashboard'))

    cur.close()
    return render_template(
        'admin/form_edit_skill.html', 
        skill=skill, 
        username=session['username']
    )

@app.route('/delete_skill/<int:skill_id>')
@login_required
def delete_skill(skill_id):
    cur = mysql.connection.cursor()
    
    # Ambil nama file ikon SEBELUM menghapus
    cur.execute("SELECT icon FROM skills WHERE id = %s", (skill_id,))
    skill_data = cur.fetchone()
    icon_filename = skill_data[0] if skill_data else None
    
    # Hapus record dari database
    cur.execute("DELETE FROM skills WHERE id = %s", (skill_id,))
    mysql.connection.commit()
    
    # Hapus file ikon dari server
    if icon_filename:
        try:
            icon_path = os.path.join(app.config['UPLOAD_FOLDER'], icon_filename)
            if os.path.exists(icon_path):
                os.remove(icon_path)
        except Exception as e:
            flash(f'Gagal menghapus file ikon: {str(e)}', 'error')
            
    cur.close()
    flash('Skill berhasil dihapus!', 'success')
    return redirect(url_for('dashboard'))

# =====================================================
# MENJALANKAN APP
# =====================================================
if __name__ == '__main__':
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)