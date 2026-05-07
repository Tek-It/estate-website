# app.py - Complete Working Version with Proper Database Access
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import bcrypt
import secrets
from datetime import datetime
import sqlite3

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'

# ============================================
# DATABASE FUNCTIONS
# ============================================

def get_db_connection():
    """Get a database connection with row factory for dictionary-like access"""
    conn = sqlite3.connect('homefinder.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialises the database with all required tables and sample data"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Properties table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS properties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            type TEXT NOT NULL,
            location TEXT NOT NULL,
            price REAL NOT NULL,
            bedrooms INTEGER DEFAULT 0,
            amenities TEXT,
            available INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Favourites table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS favourites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            property_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, property_id)
        )
    ''')
    
    # Viewings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS viewings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            property_id INTEGER NOT NULL,
            scheduled_date TIMESTAMP NOT NULL,
            status TEXT DEFAULT 'Confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    
    # Seed default users if none exist
    cursor.execute("SELECT * FROM users WHERE email = 'admin@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('admin123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('admin@homefinder.com', hashed_pw, 'admin'))
    
    cursor.execute("SELECT * FROM users WHERE email = 'supervisor@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('sup123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('supervisor@homefinder.com', hashed_pw, 'supervisor'))
    
    cursor.execute("SELECT * FROM users WHERE email = 'user@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('user123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('user@homefinder.com', hashed_pw, 'user'))
    
    # Seed sample properties if none exist
    cursor.execute("SELECT * FROM properties")
    if not cursor.fetchone():
        sample_properties = [
            ('Modern Luxury Apartment', 'Residential', 'London, Kensington', 650000, 2, 'Parking, Gym, Concierge'),
            ('Spacious Family Home', 'Residential', 'Manchester, City Centre', 425000, 4, 'Garden, Garage'),
            ('Prime Office Space', 'Commercial', 'Birmingham', 250000, 0, 'High-speed internet, Conference room'),
            ('Cozy Riverside Cottage', 'Residential', 'Cambridge', 380000, 2, 'Garden, River view'),
            ('Retail Unit', 'Commercial', 'Leeds', 180000, 0, 'High foot traffic'),
            ('Student Studio', 'Rental', 'Nottingham', 950, 1, 'Furnished, WiFi'),
            ('Beachfront Villa', 'Residential', 'Brighton', 895000, 5, 'Sea view, Pool'),
        ]
        for prop in sample_properties:
            cursor.execute('''
                INSERT INTO properties (title, type, location, price, bedrooms, amenities)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', prop)
    
    conn.commit()
    conn.close()
    print("Database initialised successfully!")

# Run initialisation
init_db()

# ============================================
# HELPER FUNCTIONS
# ============================================

def get_user(email):
    """Retrieves a user record from the database by email"""
    conn = get_db_connection()
    result = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return result

def get_user_by_id(user_id):
    """Retrieves a user record by ID"""
    conn = get_db_connection()
    result = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return result

def get_properties(filters=None):
    """Retrieves properties from database with optional filters"""
    conn = get_db_connection()
    query = "SELECT * FROM properties WHERE available = 1"
    params = []
    
    if filters:
        if filters.get('property_type'):
            query += " AND type = ?"
            params.append(filters['property_type'])
        if filters.get('location'):
            query += " AND location LIKE ?"
            params.append(f"%{filters['location']}%")
        if filters.get('min_price'):
            query += " AND price >= ?"
            params.append(float(filters['min_price']))
        if filters.get('max_price'):
            query += " AND price <= ?"
            params.append(float(filters['max_price']))
        if filters.get('min_bedrooms'):
            query += " AND bedrooms >= ?"
            params.append(int(filters['min_bedrooms']))
    
    query += " ORDER BY price"
    results = conn.execute(query, params).fetchall()
    conn.close()
    return results

def get_property_by_id(property_id):
    """Retrieves a single property by ID"""
    conn = get_db_connection()
    result = conn.execute("SELECT * FROM properties WHERE id = ?", (property_id,)).fetchone()
    conn.close()
    return result

def get_favourites(user_id):
    """Retrieves all favourite properties for a user"""
    conn = get_db_connection()
    results = conn.execute('''
        SELECT p.* FROM favourites f
        JOIN properties p ON f.property_id = p.id
        WHERE f.user_id = ? AND p.available = 1
        ORDER BY f.created_at DESC
    ''', (user_id,)).fetchall()
    conn.close()
    return results

def get_user_viewings(user_id):
    """Retrieves all viewings for a user"""
    conn = get_db_connection()
    results = conn.execute('''
        SELECT v.*, p.title, p.location, p.type, p.price
        FROM viewings v
        JOIN properties p ON v.property_id = p.id
        WHERE v.user_id = ?
        ORDER BY v.scheduled_date DESC
    ''', (user_id,)).fetchall()
    conn.close()
    return results

def get_all_users():
    """Retrieves all users for admin"""
    conn = get_db_connection()
    results = conn.execute("SELECT id, email, role, active, created_at FROM users").fetchall()
    conn.close()
    return results

def get_all_properties(include_unavailable=False):
    """Retrieves all properties for admin"""
    conn = get_db_connection()
    if include_unavailable:
        results = conn.execute("SELECT * FROM properties ORDER BY created_at DESC").fetchall()
    else:
        results = conn.execute("SELECT * FROM properties WHERE available = 1 ORDER BY created_at DESC").fetchall()
    conn.close()
    return results

def get_all_viewings():
    """Retrieves all viewings for admin/supervisor"""
    conn = get_db_connection()
    results = conn.execute('''
        SELECT v.*, u.email as user_email, p.title as property_title
        FROM viewings v
        JOIN users u ON v.user_id = u.id
        JOIN properties p ON v.property_id = p.id
        ORDER BY v.scheduled_date DESC
    ''').fetchall()
    conn.close()
    return results

def add_log(user_id, action, details=""):
    """Add a log entry"""
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO logs (user_id, action, details) VALUES (?, ?, ?)",
        (user_id, action, details)
    )
    conn.commit()
    conn.close()

def row_to_dict(row):
    """Convert a Row object to a dictionary"""
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}

# ============================================
# PAGE ROUTES
# ============================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    role = session.get('role', 'user')
    return render_template(f"{role}_dashboard.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ============================================
# AUTH API ROUTES
# ============================================

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = get_user(email)
    
    if user is None:
        return jsonify({'success': False, 'message': 'User not found'})
    
    # Convert Row to dict for easier access
    user_dict = row_to_dict(user)
    
    if user_dict['active'] != 1:
        return jsonify({'success': False, 'message': 'Account deactivated'})
    
    if bcrypt.checkpw(password.encode(), user_dict['password'].encode()):
        session['user_id'] = user_dict['id']
        session['email'] = user_dict['email']
        session['role'] = user_dict['role']
        
        add_log(user_dict['id'], 'LOGIN', 'User logged in successfully')
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'role': user_dict['role']
        })
    else:
        add_log(None, 'LOGIN_FAILED', f'Failed login attempt for {email}')
        return jsonify({'success': False, 'message': 'Invalid password'})

@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'user').lower()
    
    existing = get_user(email)
    if existing:
        return jsonify({'success': False, 'message': 'Email already exists'})
    
    hashed_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    
    conn = get_db_connection()
    conn.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                (email, hashed_pw, role))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Registration successful'})

# ============================================
# PROPERTY API ROUTES
# ============================================

@app.route('/api/properties/search', methods=['POST'])
def api_search_properties():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json() or {}
    filters = {
        'property_type': data.get('property_type'),
        'location': data.get('location'),
        'min_price': data.get('min_price'),
        'max_price': data.get('max_price'),
        'min_bedrooms': data.get('min_bedrooms')
    }
    # Remove None values
    filters = {k: v for k, v in filters.items() if v}
    
    properties = get_properties(filters)
    
    # Convert Rows to dicts
    properties_list = [row_to_dict(prop) for prop in properties]
    
    return jsonify({'success': True, 'properties': properties_list})

@app.route('/api/properties/<int:property_id>')
def api_get_property(property_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    property = get_property_by_id(property_id)
    if property:
        return jsonify({'success': True, 'property': row_to_dict(property)})
    return jsonify({'success': False, 'message': 'Property not found'})

# ============================================
# FAVOURITES API ROUTES
# ============================================

@app.route('/api/favourites', methods=['GET'])
def api_get_favourites():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    favourites = get_favourites(session['user_id'])
    favourites_list = [row_to_dict(fav) for fav in favourites]
    
    return jsonify({'success': True, 'favourites': favourites_list})

@app.route('/api/favourites/add', methods=['POST'])
def api_add_favourite():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    
    conn = get_db_connection()
    
    # Check if already in favourites
    existing = conn.execute(
        "SELECT * FROM favourites WHERE user_id = ? AND property_id = ?",
        (session['user_id'], property_id)
    ).fetchone()
    
    if existing:
        conn.close()
        return jsonify({'success': False, 'message': 'Already in favourites'})
    
    # Add to favourites
    conn.execute(
        "INSERT INTO favourites (user_id, property_id) VALUES (?, ?)",
        (session['user_id'], property_id)
    )
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'ADD_FAVOURITE', f'Added property {property_id} to favourites')
    
    return jsonify({'success': True, 'message': 'Added to favourites'})

@app.route('/api/favourites/remove', methods=['POST'])
def api_remove_favourite():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    
    conn = get_db_connection()
    conn.execute(
        "DELETE FROM favourites WHERE user_id = ? AND property_id = ?",
        (session['user_id'], property_id)
    )
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'REMOVE_FAVOURITE', f'Removed property {property_id} from favourites')
    
    return jsonify({'success': True, 'message': 'Removed from favourites'})

# ============================================
# VIEWINGS API ROUTES
# ============================================

@app.route('/api/viewings', methods=['GET'])
def api_get_viewings():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    viewings = get_user_viewings(session['user_id'])
    viewings_list = [row_to_dict(viewing) for viewing in viewings]
    
    return jsonify({'success': True, 'viewings': viewings_list})

@app.route('/api/viewings/schedule', methods=['POST'])
def api_schedule_viewing():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    viewing_date = data.get('viewing_date')
    
    if not viewing_date:
        return jsonify({'success': False, 'message': 'Please select a date and time'})
    
    # Check property exists and is available
    property = get_property_by_id(property_id)
    if property is None:
        return jsonify({'success': False, 'message': 'Property not found'})
    
    property_dict = row_to_dict(property)
    
    if property_dict['available'] != 1:
        return jsonify({'success': False, 'message': 'Property is not available'})
    
    # Check for double booking
    conn = get_db_connection()
    existing = conn.execute(
        "SELECT * FROM viewings WHERE property_id = ? AND scheduled_date = ? AND status != 'Cancelled'",
        (property_id, viewing_date)
    ).fetchone()
    
    if existing:
        conn.close()
        return jsonify({'success': False, 'message': 'This time slot is already booked'})
    
    # Schedule the viewing
    conn.execute(
        "INSERT INTO viewings (user_id, property_id, scheduled_date, status) VALUES (?, ?, ?, ?)",
        (session['user_id'], property_id, viewing_date, 'Confirmed')
    )
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'SCHEDULE_VIEWING', f'Scheduled viewing for property {property_id} on {viewing_date}')
    
    # Simulate email confirmation
    print(f"\n📧 EMAIL CONFIRMATION SENT")
    print(f"   To: {session['email']}")
    print(f"   Subject: Viewing Confirmation - {property_dict['title']}")
    print(f"   Property: {property_dict['title']}")
    print(f"   Location: {property_dict['location']}")
    print(f"   Date: {viewing_date}")
    print(f"   Status: Confirmed\n")
    
    return jsonify({'success': True, 'message': f'Viewing scheduled for {viewing_date}'})

@app.route('/api/viewings/cancel', methods=['POST'])
def api_cancel_viewing():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json()
    appointment_id = data.get('appointment_id')
    
    conn = get_db_connection()
    
    # Verify ownership
    viewing = conn.execute(
        "SELECT * FROM viewings WHERE id = ? AND user_id = ?",
        (appointment_id, session['user_id'])
    ).fetchone()
    
    if not viewing:
        conn.close()
        return jsonify({'success': False, 'message': 'Appointment not found'})
    
    conn.execute(
        "UPDATE viewings SET status = 'Cancelled' WHERE id = ?",
        (appointment_id,)
    )
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'CANCEL_VIEWING', f'Cancelled viewing appointment {appointment_id}')
    
    return jsonify({'success': True, 'message': 'Viewing cancelled'})

# ============================================
# SUBSCRIPTION API ROUTES
# ============================================

@app.route('/api/subscribe', methods=['POST'])
def api_subscribe():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.get_json()
    property_type = data.get('property_type')
    
    # Create subscriptions table if not exists
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            property_type TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, property_type)
        )
    ''')
    
    conn.execute(
        "INSERT OR REPLACE INTO subscriptions (user_id, property_type) VALUES (?, ?)",
        (session['user_id'], property_type)
    )
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'SUBSCRIBE', f'Subscribed to {property_type} notifications')
    
    return jsonify({'success': True, 'message': f'Subscribed to {property_type} notifications'})

# ============================================
# ADMIN API ROUTES
# ============================================

@app.route('/api/admin/properties/all')
def api_admin_properties():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    properties = get_all_properties(include_unavailable=True)
    properties_list = [row_to_dict(prop) for prop in properties]
    
    return jsonify({'success': True, 'properties': properties_list})

@app.route('/api/admin/properties/add', methods=['POST'])
def api_admin_add_property():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    
    conn = get_db_connection()
    conn.execute('''
        INSERT INTO properties (title, type, location, price, bedrooms, amenities)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (data['title'], data['property_type'], data['location'], 
          data['price'], data['bedrooms'], data['amenities']))
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'ADD_PROPERTY', f'Added property: {data["title"]}')
    
    return jsonify({'success': True, 'message': 'Property added successfully'})

@app.route('/api/admin/properties/update', methods=['POST'])
def api_admin_update_property():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    
    conn = get_db_connection()
    
    if data.get('title'):
        conn.execute("UPDATE properties SET title = ? WHERE id = ?", (data['title'], property_id))
    if data.get('location'):
        conn.execute("UPDATE properties SET location = ? WHERE id = ?", (data['location'], property_id))
    if data.get('price'):
        conn.execute("UPDATE properties SET price = ? WHERE id = ?", (data['price'], property_id))
    
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'UPDATE_PROPERTY', f'Updated property {property_id}')
    
    return jsonify({'success': True, 'message': 'Property updated'})

@app.route('/api/admin/properties/delete', methods=['POST'])
def api_admin_delete_property():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    
    conn = get_db_connection()
    conn.execute("UPDATE properties SET available = 0 WHERE id = ?", (property_id,))
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'DELETE_PROPERTY', f'Deleted property {property_id}')
    
    return jsonify({'success': True, 'message': 'Property deleted'})

@app.route('/api/admin/properties/restore', methods=['POST'])
def api_admin_restore_property():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    property_id = data.get('property_id')
    
    conn = get_db_connection()
    conn.execute("UPDATE properties SET available = 1 WHERE id = ?", (property_id,))
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'RESTORE_PROPERTY', f'Restored property {property_id}')
    
    return jsonify({'success': True, 'message': 'Property restored'})

@app.route('/api/admin/users')
def api_admin_users():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    users = get_all_users()
    users_list = [row_to_dict(user) for user in users]
    
    return jsonify({'success': True, 'users': users_list})

@app.route('/api/admin/users/manage', methods=['POST'])
def api_admin_manage_user():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    user_id = data.get('user_id')
    action = data.get('action')
    
    is_active = 1 if action == 'activate' else 0
    
    conn = get_db_connection()
    conn.execute("UPDATE users SET active = ? WHERE id = ?", (is_active, user_id))
    conn.commit()
    conn.close()
    
    add_log(session['user_id'], 'MANAGE_USER', f'{action}d user {user_id}')
    
    return jsonify({'success': True, 'message': f'User {action}d successfully'})

@app.route('/api/admin/bookings')
def api_admin_bookings():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    viewings = get_all_viewings()
    viewings_list = [row_to_dict(viewing) for viewing in viewings]
    
    return jsonify({'success': True, 'bookings': viewings_list})

# ============================================
# SUPERVISOR API ROUTES
# ============================================

@app.route('/api/supervisor/report', methods=['POST'])
def api_supervisor_report():
    if session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    data = request.get_json()
    year = data.get('year')
    month = data.get('month')
    
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year+1}-01-01"
    else:
        end_date = f"{year}-{month+1:02d}-01"
    
    conn = get_db_connection()
    
    # Total inquiries (viewings)
    inquiries = conn.execute(
        "SELECT COUNT(*) as count FROM viewings WHERE created_at >= ? AND created_at < ?",
        (start_date, end_date)
    ).fetchone()
    
    # Users with favourites
    users_with_fav = conn.execute(
        "SELECT COUNT(DISTINCT user_id) as count FROM favourites WHERE created_at >= ? AND created_at < ?",
        (start_date, end_date)
    ).fetchone()
    
    # Total saved properties
    total_saved = conn.execute(
        "SELECT COUNT(*) as count FROM favourites WHERE created_at >= ? AND created_at < ?",
        (start_date, end_date)
    ).fetchone()
    
    # Search trends by property type
    trends = conn.execute('''
        SELECT p.type, COUNT(*) as count
        FROM viewings v
        JOIN properties p ON v.property_id = p.id
        WHERE v.created_at >= ? AND v.created_at < ?
        GROUP BY p.type
        ORDER BY count DESC
    ''', (start_date, end_date)).fetchall()
    
    # Top locations
    locations = conn.execute('''
        SELECT p.location, COUNT(*) as count
        FROM viewings v
        JOIN properties p ON v.property_id = p.id
        WHERE v.created_at >= ? AND v.created_at < ?
        GROUP BY p.location
        ORDER BY count DESC
        LIMIT 5
    ''', (start_date, end_date)).fetchall()
    
    # New users
    new_users = conn.execute(
        "SELECT COUNT(*) as count FROM users WHERE created_at >= ? AND created_at < ?",
        (start_date, end_date)
    ).fetchone()
    
    conn.close()
    
    # Convert Rows to dicts
    trends_list = [row_to_dict(t) for t in trends]
    locations_list = [row_to_dict(l) for l in locations]
    
    add_log(session['user_id'], 'GENERATE_REPORT', f'Generated report for {month}/{year}')
    
    return jsonify({
        'success': True,
        'report': {
            'period': f"{month}/{year}",
            'total_inquiries': inquiries['count'] if inquiries else 0,
            'users_with_favourites': users_with_fav['count'] if users_with_fav else 0,
            'total_saved_properties': total_saved['count'] if total_saved else 0,
            'search_trends': trends_list,
            'top_locations': locations_list,
            'new_users': new_users['count'] if new_users else 0
        }
    })

@app.route('/api/supervisor/logs')
def api_supervisor_logs():
    if session.get('role') != 'supervisor':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    conn = get_db_connection()
    logs = conn.execute('''
        SELECT * FROM logs ORDER BY created_at DESC LIMIT 100
    ''').fetchall()
    conn.close()
    
    logs_list = [row_to_dict(log) for log in logs]
    
    return jsonify({'success': True, 'logs': logs_list})

# ============================================
# MAIN ENTRY POINT
# ============================================

if __name__ == '__main__':
    print("\n" + "="*50)
    print("     HOMEFINDER PORTAL")
    print("     Server Starting...")
    print("="*50)
    print("\n🔐 Login Credentials:")
    print("   Admin:      admin@homefinder.com / admin123")
    print("   Supervisor: supervisor@homefinder.com / sup123")
    print("   User:       user@homefinder.com / user123")
    print("\n📊 Database: homefinder.db")
    print("🌐 Open: http://localhost:5000")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)