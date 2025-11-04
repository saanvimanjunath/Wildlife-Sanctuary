from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from mysql.connector import Error
from functools import wraps
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production'

# Database configuration
DB_CONFIG = {
    'user': 'root',
    'password': 'Saan@2004.',
    'host': '127.0.0.1',
    'database': 'wildlife_sanctuary'
}

# User credentials and roles
USERS = {
    'admin_user': {'password': 'Admin@123', 'role': 'admin'},
    'vet_user': {'password': 'Vet@123', 'role': 'vet'},
    'viewer_user': {'password': 'Viewer@123', 'role': 'viewer'}
}

# Database connection helper
def get_db_connection(username=None, password=None):
    try:
        if username and password:
            config = DB_CONFIG.copy()
            config['user'] = username
            config['password'] = password
            return mysql.connector.connect(**config)
        return mysql.connector.connect(**DB_CONFIG)
    except Error as e:
        print(f"Database connection error: {e}")
        return None

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Role required decorator
def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Routes
@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username in USERS and USERS[username]['password'] == password:
            session['username'] = username
            session['role'] = USERS[username]['role']
            flash(f'Welcome, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials. Please try again.', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('logout'))
    
    cursor = conn.cursor(dictionary=True)
    stats = {}
    
    try:
        cursor.execute("SELECT COUNT(*) as total FROM ANIMALS")
        stats['total_animals'] = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM STAFF")
        stats['total_staff'] = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM ENCLOSURE")
        stats['total_enclosures'] = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM TREATMENT")
        stats['total_treatments'] = cursor.fetchone()['total']
    except Error as e:
        print(f"Error fetching stats: {e}")
    finally:
        cursor.close()
        conn.close()
    
    return render_template('dashboard.html', stats=stats)

# ANIMALS Routes
@app.route('/animals')
@login_required
def view_animals():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.*, r.RescueDate, r.Location as RescueLocation, 
                   e.Type as EnclosureType, e.Location as EnclosureLocation
            FROM ANIMALS a
            LEFT JOIN RESCUE r ON a.RescueID = r.RescueID
            LEFT JOIN ENCLOSURE e ON a.EnclosureID = e.EnclosureID
            ORDER BY a.AnimalID
        """)
        animals = cursor.fetchall()
    except Error as e:
        flash(f'Error fetching animals: {e}', 'danger')
        animals = []
    finally:
        cursor.close()
        conn.close()
    
    return render_template('animals.html', animals=animals)

@app.route('/animals/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'vet')
def add_animal():
    if request.method == 'POST':
        conn = get_db_connection(session['username'], USERS[session['username']]['password'])
        if not conn:
            flash('Database connection error.', 'danger')
            return redirect(url_for('view_animals'))
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO ANIMALS (AnimalID, Species, Age, Gender, `Condition`, Status, RescueID, EnclosureID)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                request.form['animal_id'],
                request.form['species'],
                request.form['age'],
                request.form['gender'],
                request.form['condition'],
                request.form['status'],
                request.form['rescue_id'],
                request.form['enclosure_id']
            ))
            conn.commit()
            flash('Animal added successfully!', 'success')
        except Error as e:
            flash(f'Error adding animal: {e}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('view_animals'))
    
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT RescueID, RescueDate, Location FROM RESCUE ORDER BY RescueID")
    rescues = cursor.fetchall()
    cursor.execute("SELECT EnclosureID, Type, Location FROM ENCLOSURE ORDER BY EnclosureID")
    enclosures = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('add_animal.html', rescues=rescues, enclosures=enclosures)

@app.route('/animals/update/<animal_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'vet')
def update_animal(animal_id):
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('view_animals'))
    
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        try:
            cursor.execute("""
                UPDATE ANIMALS 
                SET Species=%s, Age=%s, Gender=%s, `Condition`=%s, Status=%s, 
                    RescueID=%s, EnclosureID=%s
                WHERE AnimalID=%s
            """, (
                request.form['species'],
                request.form['age'],
                request.form['gender'],
                request.form['condition'],
                request.form['status'],
                request.form['rescue_id'],
                request.form['enclosure_id'],
                animal_id
            ))
            conn.commit()
            flash('Animal updated successfully!', 'success')
        except Error as e:
            flash(f'Error updating animal: {e}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('view_animals'))
    
    cursor.execute("SELECT * FROM ANIMALS WHERE AnimalID = %s", (animal_id,))
    animal = cursor.fetchone()
    cursor.execute("SELECT RescueID, RescueDate, Location FROM RESCUE ORDER BY RescueID")
    rescues = cursor.fetchall()
    cursor.execute("SELECT EnclosureID, Type, Location FROM ENCLOSURE ORDER BY EnclosureID")
    enclosures = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('update_animal.html', animal=animal, rescues=rescues, enclosures=enclosures)

@app.route('/animals/delete/<animal_id>', methods=['POST'])
@login_required
@role_required('admin')
def delete_animal(animal_id):
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('view_animals'))
    
    cursor = conn.cursor()
    try:
        # Delete related records first (due to foreign key constraints)
        cursor.execute("DELETE FROM DIET WHERE Animal_ID = %s", (animal_id,))
        cursor.execute("DELETE FROM TREATMENT WHERE Animal_ID = %s", (animal_id,))
        cursor.execute("DELETE FROM `RELEASE` WHERE Animal_ID = %s", (animal_id,))
        cursor.execute("DELETE FROM ANIMALS WHERE AnimalID = %s", (animal_id,))
        conn.commit()
        flash(f'Animal {animal_id} and all related records deleted successfully!', 'success')
    except Error as e:
        conn.rollback()
        flash(f'Error deleting animal: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('view_animals'))

# TREATMENT Routes
@app.route('/treatments')
@login_required
def view_treatments():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT t.*, a.Species, s.Name as VetName
            FROM TREATMENT t
            LEFT JOIN ANIMALS a ON t.Animal_ID = a.AnimalID
            LEFT JOIN STAFF s ON t.Vet_ID = s.Staff_ID
            ORDER BY t.St_date DESC
        """)
        treatments = cursor.fetchall()
    except Error as e:
        flash(f'Error fetching treatments: {e}', 'danger')
        treatments = []
    finally:
        cursor.close()
        conn.close()
    
    return render_template('treatments.html', treatments=treatments)

@app.route('/treatments/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'vet')
def add_treatment():
    if request.method == 'POST':
        conn = get_db_connection(session['username'], USERS[session['username']]['password'])
        if not conn:
            flash('Database connection error.', 'danger')
            return redirect(url_for('view_treatments'))
        
        cursor = conn.cursor()
        try:
            end_date = request.form.get('end_date') if request.form.get('end_date') else None
            cursor.execute("""
                INSERT INTO TREATMENT (TreatmentID, Animal_ID, Vet_ID, Medicine, `Procedure`, St_date, End_date, Outcome)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                request.form['treatment_id'],
                request.form['animal_id'],
                request.form['vet_id'],
                request.form['medicine'],
                request.form['procedure'],
                request.form['st_date'],
                end_date,
                request.form['outcome']
            ))
            conn.commit()
            flash('Treatment added successfully!', 'success')
        except Error as e:
            flash(f'Error adding treatment: {e}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('view_treatments'))
    
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT AnimalID, Species FROM ANIMALS ORDER BY AnimalID")
    animals = cursor.fetchall()
    cursor.execute("SELECT Staff_ID, Name FROM STAFF WHERE Role = 'Veterinarian' ORDER BY Staff_ID")
    vets = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('add_treatment.html', animals=animals, vets=vets)

@app.route('/treatments/delete/<treatment_id>', methods=['POST'])
@login_required
@role_required('admin')
def delete_treatment(treatment_id):
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('view_treatments'))
    
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM TREATMENT WHERE TreatmentID = %s", (treatment_id,))
        conn.commit()
        flash(f'Treatment {treatment_id} deleted successfully!', 'success')
    except Error as e:
        flash(f'Error deleting treatment: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('view_treatments'))

# DIET Routes
@app.route('/diets')
@login_required
def view_diets():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT d.*, a.Species, a.AnimalID
            FROM DIET d
            LEFT JOIN ANIMALS a ON d.Animal_ID = a.AnimalID
            ORDER BY d.FeedingTime
        """)
        diets = cursor.fetchall()
    except Error as e:
        flash(f'Error fetching diets: {e}', 'danger')
        diets = []
    finally:
        cursor.close()
        conn.close()
    
    return render_template('diets.html', diets=diets)

@app.route('/diets/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'vet')
def add_diet():
    if request.method == 'POST':
        conn = get_db_connection(session['username'], USERS[session['username']]['password'])
        if not conn:
            flash('Database connection error.', 'danger')
            return redirect(url_for('view_diets'))
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO DIET (DietID, Animal_ID, FoodType, Quantity, FeedingTime)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                request.form['diet_id'],
                request.form['animal_id'],
                request.form['food_type'],
                request.form['quantity'],
                request.form['feeding_time']
            ))
            conn.commit()
            flash('Diet added successfully!', 'success')
        except Error as e:
            flash(f'Error adding diet: {e}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('view_diets'))
    
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT AnimalID, Species FROM ANIMALS ORDER BY AnimalID")
    animals = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('add_diet.html', animals=animals)

@app.route('/diets/delete/<diet_id>', methods=['POST'])
@login_required
@role_required('admin')
def delete_diet(diet_id):
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('view_diets'))
    
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM DIET WHERE DietID = %s", (diet_id,))
        conn.commit()
        flash(f'Diet plan {diet_id} deleted successfully!', 'success')
    except Error as e:
        flash(f'Error deleting diet: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('view_diets'))

# RELEASE Routes
@app.route('/releases')
@login_required
def view_releases():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('dashboard'))
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT r.*, a.Species, a.AnimalID
            FROM `RELEASE` r
            LEFT JOIN ANIMALS a ON r.Animal_ID = a.AnimalID
            ORDER BY r.ReleaseDate DESC
        """)
        releases = cursor.fetchall()
    except Error as e:
        flash(f'Error fetching releases: {e}', 'danger')
        releases = []
    finally:
        cursor.close()
        conn.close()
    
    return render_template('releases.html', releases=releases)

@app.route('/releases/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'vet')
def add_release():
    if request.method == 'POST':
        conn = get_db_connection(session['username'], USERS[session['username']]['password'])
        if not conn:
            flash('Database connection error.', 'danger')
            return redirect(url_for('view_releases'))
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO `RELEASE` (ReleaseID, ReleaseDate, ReleaseLocation, ReleaseStatus, Animal_ID)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                request.form['release_id'],
                request.form['release_date'],
                request.form['release_location'],
                request.form['release_status'],
                request.form['animal_id']
            ))
            conn.commit()
            flash('Release record added successfully!', 'success')
        except Error as e:
            flash(f'Error adding release: {e}', 'danger')
        finally:
            cursor.close()
            conn.close()
        
        return redirect(url_for('view_releases'))
    
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT AnimalID, Species, Status FROM ANIMALS ORDER BY AnimalID")
    animals = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('add_release.html', animals=animals)

@app.route('/releases/delete/<release_id>', methods=['POST'])
@login_required
@role_required('admin')
def delete_release(release_id):
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    if not conn:
        flash('Database connection error.', 'danger')
        return redirect(url_for('view_releases'))
    
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM `RELEASE` WHERE ReleaseID = %s", (release_id,))
        conn.commit()
        flash(f'Release record {release_id} deleted successfully!', 'success')
    except Error as e:
        flash(f'Error deleting release: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('view_releases'))

# ADMIN-ONLY Routes
@app.route('/staff')
@login_required
@role_required('admin')
def view_staff():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM STAFF ORDER BY Staff_ID")
    staff = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('staff.html', staff=staff)

@app.route('/enclosures')
@login_required
@role_required('admin')
def view_enclosures():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT e.*, s.Name as CaretakerName
        FROM ENCLOSURE e
        LEFT JOIN STAFF s ON e.Caretaker_ID = s.Staff_ID
        ORDER BY e.EnclosureID
    """)
    enclosures = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('enclosures.html', enclosures=enclosures)

# Admin Tools - Using Stored Procedures
@app.route('/admin/tools')
@login_required
@role_required('admin')
def admin_tools():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    
    # Get animals for status update
    cursor.execute("SELECT AnimalID, Species, Status FROM ANIMALS ORDER BY AnimalID")
    animals = cursor.fetchall()
    
    # Get caretakers for assignment
    cursor.execute("SELECT Staff_ID, Name FROM STAFF WHERE Role = 'Caretaker' ORDER BY Name")
    caretakers = cursor.fetchall()
    
    # Get enclosures with current caretaker info
    cursor.execute("""
        SELECT e.*, s.Name as CaretakerName, s.ContactInfo as CaretakerContact
        FROM ENCLOSURE e
        LEFT JOIN STAFF s ON e.Caretaker_ID = s.Staff_ID
        ORDER BY e.EnclosureID
    """)
    enclosures = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin_tools.html', animals=animals, caretakers=caretakers, enclosures=enclosures)

@app.route('/admin/update-status', methods=['POST'])
@login_required
@role_required('admin')
def admin_update_status():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor()
    
    try:
        animal_id = request.form['animal_id']
        new_status = request.form['new_status']
        
        # Call stored procedure
        cursor.callproc('update_animal_status', [animal_id, new_status])
        conn.commit()
        
        flash(f'Animal {animal_id} status updated to "{new_status}" using stored procedure!', 'success')
    except Error as e:
        flash(f'Error updating status: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin_tools'))

@app.route('/admin/assign-caretaker', methods=['POST'])
@login_required
@role_required('admin')
def admin_assign_caretaker():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor()
    
    try:
        staff_id = request.form['staff_id']
        enclosure_id = request.form['enclosure_id']
        
        # Call stored procedure
        cursor.callproc('assign_caretaker_to_enclosure', [staff_id, enclosure_id])
        conn.commit()
        
        flash(f'Caretaker {staff_id} assigned to enclosure {enclosure_id} using stored procedure!', 'success')
    except Error as e:
        flash(f'Error assigning caretaker: {e}', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('admin_tools'))

@app.route('/reports')
@login_required
def reports():
    conn = get_db_connection(session['username'], USERS[session['username']]['password'])
    cursor = conn.cursor(dictionary=True)
    
    reports_data = {}
    custom_stats = {}
    avg_ages = []
    
    try:
        # Basic aggregations
        cursor.execute("SELECT Status, COUNT(*) as count FROM ANIMALS GROUP BY Status")
        reports_data['by_status'] = cursor.fetchall()
        
        cursor.execute("SELECT Species, COUNT(*) as count FROM ANIMALS GROUP BY Species ORDER BY count DESC")
        reports_data['by_species'] = cursor.fetchall()
        
        cursor.execute("SELECT COUNT(*) as total FROM ENCLOSURE")
        reports_data['total_enclosures'] = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM STAFF")
        reports_data['total_staff'] = cursor.fetchone()['total']
        
        # Use stored procedure
        cursor.callproc('log_treatment_summary')
        for result in cursor.stored_results():
            reports_data['treatment_summary'] = result.fetchall()
        
        # Use custom functions
        # 1. get_total_animals()
        cursor.execute("SELECT get_total_animals() as total")
        custom_stats['total_animals'] = cursor.fetchone()['total']
        
        # 2. get_animal_count_by_status() for different statuses
        cursor.execute("SELECT get_animal_count_by_status('Rehabilitating') as count")
        custom_stats['rehabilitating_count'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT get_animal_count_by_status('Released') as count")
        custom_stats['released_count'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT get_animal_count_by_status('Under Treatment') as count")
        custom_stats['under_treatment_count'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT get_animal_count_by_status('Long-Term Care') as count")
        custom_stats['long_term_count'] = cursor.fetchone()['count']
        
        # 3. get_average_age_by_species() for each species
        cursor.execute("SELECT DISTINCT Species FROM ANIMALS ORDER BY Species")
        species_list = cursor.fetchall()
        
        for species_row in species_list:
            species = species_row['Species']
            cursor.execute(f"SELECT get_average_age_by_species('{species}') as avg_age")
            avg_age = cursor.fetchone()['avg_age']
            
            cursor.execute("SELECT COUNT(*) as count FROM ANIMALS WHERE Species = %s", (species,))
            count = cursor.fetchone()['count']
            
            avg_ages.append({
                'species': species,
                'avg_age': float(avg_age) if avg_age else None,
                'count': count
            })
        
    except Error as e:
        flash(f'Error generating reports: {e}', 'danger')
        print(f"Report error: {e}")
    finally:
        cursor.close()
        conn.close()
    
    return render_template('reports.html', reports=reports_data, custom_stats=custom_stats, avg_ages=avg_ages)

if __name__ == '__main__':
    app.run(debug=True, port=5000)