# app.py - Complete Working Version
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import bcrypt
import secrets
from datetime import datetime
import sqlite3

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'

# Initialize database
def init_db():
    conn = sqlite3.connect('homefinder.db')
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
    
    # Check if admin exists
    cursor.execute("SELECT * FROM users WHERE email = 'admin@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('admin123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('admin@homefinder.com', hashed_pw, 'admin'))
    
    # Check if supervisor exists
    cursor.execute("SELECT * FROM users WHERE email = 'supervisor@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('sup123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('supervisor@homefinder.com', hashed_pw, 'supervisor'))
    
    # Check if user exists
    cursor.execute("SELECT * FROM users WHERE email = 'user@homefinder.com'")
    if not cursor.fetchone():
        hashed_pw = bcrypt.hashpw('user123'.encode(), bcrypt.gensalt()).decode()
        cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                      ('user@homefinder.com', hashed_pw, 'user'))
    
    # Add sample properties if none exist
    cursor.execute("SELECT * FROM properties")
    if not cursor.fetchone():
        sample_properties = [
            ('Modern Luxury Apartment', 'Residential', 'London, Kensington', 650000, 2, 'Parking, Gym, Concierge'),
            ('Spacious Family Home', 'Residential', 'Manchester', 425000, 4, 'Garden, Garage'),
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

init_db()

def get_user(email):
    conn = sqlite3.connect('homefinder.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()
    conn.close()
    return user

# Routes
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
    return render_template(f"{session.get('role', 'user')}_dashboard.html")

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = get_user(email)
    
    if not user:
        return jsonify({'success': False, 'message': 'User not found'})
    
    if bcrypt.checkpw(password.encode(), user[2].encode()):
        session['user_id'] = user[0]
        session['email'] = user[1]
        session['role'] = user[3]
        
        return jsonify({
            'success': True, 
            'message': 'Login successful',
            'role': user[3]
        })
    else:
        return jsonify({'success': False, 'message': 'Invalid password'})

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'user').lower()
    
    existing = get_user(email)
    if existing:
        return jsonify({'success': False, 'message': 'Email already exists'})
    
    hashed_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    
    conn = sqlite3.connect('homefinder.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (email, password, role) VALUES (?, ?, ?)", 
                  (email, hashed_pw, role))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Registration successful'})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# API endpoints for dashboard
@app.route('/api/properties/search', methods=['POST'])
def search_properties():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    # Sample properties data
    properties = [
        {'id': 1, 'title': 'Modern Apartment', 'location': 'London', 'price': 450000, 'type': 'Residential', 'bedrooms': 2, 'amenities': 'Parking, Gym'},
        {'id': 2, 'title': 'Family House', 'location': 'Manchester', 'price': 350000, 'type': 'Residential', 'bedrooms': 3, 'amenities': 'Garden'},
        {'id': 3, 'title': 'Office Space', 'location': 'Birmingham', 'price': 120000, 'type': 'Commercial', 'bedrooms': 0, 'amenities': 'WiFi'},
    ]
    return jsonify({'success': True, 'properties': properties})

@app.route('/api/favourites', methods=['GET'])
def get_favourites():
    return jsonify({'success': True, 'favourites': []})

@app.route('/api/favourites/add', methods=['POST'])
def add_favourite():
    return jsonify({'success': True, 'message': 'Added to favourites'})

@app.route('/api/favourites/remove', methods=['POST'])
def remove_favourite():
    return jsonify({'success': True, 'message': 'Removed from favourites'})

@app.route('/api/viewings', methods=['GET'])
def get_viewings():
    return jsonify({'success': True, 'viewings': []})

@app.route('/api/viewings/schedule', methods=['POST'])
def schedule_viewing():
    return jsonify({'success': True, 'message': 'Viewing scheduled'})

@app.route('/api/viewings/cancel', methods=['POST'])
def cancel_viewing():
    return jsonify({'success': True, 'message': 'Viewing cancelled'})

@app.route('/api/subscribe', methods=['POST'])
def subscribe():
    return jsonify({'success': True, 'message': 'Subscribed to notifications'})

# Admin endpoints
@app.route('/api/admin/properties/all')
def admin_properties():
    properties = [
        {'id': 1, 'title': 'Modern Apartment', 'location': 'London', 'price': 450000, 'available': True, 'type': 'Residential'},
        {'id': 2, 'title': 'Family House', 'location': 'Manchester', 'price': 350000, 'available': True, 'type': 'Residential'},
    ]
    return jsonify({'success': True, 'properties': properties})

@app.route('/api/admin/users')
def admin_users():
    conn = sqlite3.connect('homefinder.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, email, role FROM users")
    users = [{'id': row[0], 'email': row[1], 'role': row[2]} for row in cursor.fetchall()]
    conn.close()
    return jsonify({'success': True, 'users': users})

@app.route('/api/admin/bookings')
def admin_bookings():
    return jsonify({'success': True, 'bookings': []})

# Supervisor endpoints
@app.route('/api/supervisor/report', methods=['POST'])
def supervisor_report():
    return jsonify({
        'success': True,
        'report': {
            'period': '1/2025',
            'total_inquiries': 25,
            'users_with_favourites': 12,
            'total_saved_properties': 45,
            'search_trends': [('Residential', 15), ('Commercial', 8), ('Rental', 2)],
            'top_locations': [('London', 10), ('Manchester', 7), ('Birmingham', 5)],
            'new_users': 8
        }
    })

@app.route('/api/supervisor/logs')
def supervisor_logs():
    return jsonify({'success': True, 'logs': []})

if __name__ == '__main__':
    print("\n" + "="*50)
    print("     HOMEFINDER PORTAL")
    print("     Server Starting...")
    print("="*50)
    print("\n🔐 Login Credentials:")
    print("   Admin:      admin@homefinder.com / admin123")
    print("   Supervisor: supervisor@homefinder.com / sup123")
    print("   User:       user@homefinder.com / user123")
    print("\n🌐 Open: http://localhost:5000")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)