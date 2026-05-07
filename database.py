# database.py - SQLite Database Manager
import sqlite3
from datetime import datetime
from contextlib import contextmanager

class Database:
    def __init__(self, db_path="homefinder.db"):
        self.db_path = db_path
        self.init_db()
    
    @contextmanager
    def get_cursor(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def execute_query(self, query, params=None):
        with self.get_cursor() as cursor:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            if query.strip().upper().startswith('SELECT'):
                return [dict(row) for row in cursor.fetchall()]
            return cursor.rowcount
    
    def init_db(self):
        queries = [
            '''
            CREATE TABLE IF NOT EXISTS Users (
                UserID INTEGER PRIMARY KEY AUTOINCREMENT,
                Email TEXT UNIQUE NOT NULL,
                PasswordHash TEXT NOT NULL,
                Role TEXT DEFAULT 'User',
                CreatedDate TIMESTAMP,
                LastLogin TIMESTAMP,
                IsActive INTEGER DEFAULT 1
            )
            ''',
            '''
            CREATE TABLE IF NOT EXISTS Properties (
                PropertyID INTEGER PRIMARY KEY AUTOINCREMENT,
                Title TEXT NOT NULL,
                PropertyType TEXT NOT NULL,
                Location TEXT NOT NULL,
                Price REAL NOT NULL,
                Bedrooms INTEGER DEFAULT 0,
                Amenities TEXT,
                AddedBy INTEGER,
                AddedDate TIMESTAMP,
                IsAvailable INTEGER DEFAULT 1
            )
            ''',
            '''
            CREATE TABLE IF NOT EXISTS Favourites (
                FavouriteID INTEGER PRIMARY KEY AUTOINCREMENT,
                UserID INTEGER NOT NULL,
                PropertyID INTEGER NOT NULL,
                AddedDate TIMESTAMP,
                UNIQUE(UserID, PropertyID)
            )
            ''',
            '''
            CREATE TABLE IF NOT EXISTS ViewingAppointments (
                AppointmentID INTEGER PRIMARY KEY AUTOINCREMENT,
                UserID INTEGER NOT NULL,
                PropertyID INTEGER NOT NULL,
                ScheduledDate TIMESTAMP NOT NULL,
                Status TEXT DEFAULT 'Confirmed',
                ConfirmationSent INTEGER DEFAULT 0,
                CreatedDate TIMESTAMP
            )
            ''',
            '''
            CREATE TABLE IF NOT EXISTS SystemLogs (
                LogID INTEGER PRIMARY KEY AUTOINCREMENT,
                UserID INTEGER,
                Action TEXT NOT NULL,
                Details TEXT,
                Timestamp TIMESTAMP
            )
            ''',
            '''
            CREATE TABLE IF NOT EXISTS Subscriptions (
                SubscriptionID INTEGER PRIMARY KEY AUTOINCREMENT,
                UserID INTEGER NOT NULL,
                PropertyType TEXT NOT NULL,
                SubscribedDate TIMESTAMP
            )
            '''
        ]
        
        for query in queries:
            self.execute_query(query)
        print("Database initialized")
        
        # Seed data if empty
        self.seed_data()
    
    def seed_data(self):
        users = self.execute_query("SELECT COUNT(*) as count FROM Users")
        if users and users[0]['count'] > 0:
            return
        
        import bcrypt
        
        # Create users
        users_data = [
            ("admin@homefinder.com", bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode(), "Admin"),
            ("supervisor@homefinder.com", bcrypt.hashpw(b"sup123", bcrypt.gensalt()).decode(), "Supervisor"),
            ("user@homefinder.com", bcrypt.hashpw(b"user123", bcrypt.gensalt()).decode(), "User"),
        ]
        
        for email, pwd, role in users_data:
            self.execute_query(
                "INSERT INTO Users (Email, PasswordHash, Role, CreatedDate, IsActive) VALUES (?, ?, ?, ?, ?)",
                (email, pwd, role, datetime.now(), 1)
            )
        
        # Get admin ID
        admin = self.execute_query("SELECT UserID FROM Users WHERE Email = 'admin@homefinder.com'")
        admin_id = admin[0]['UserID'] if admin else None
        
        # Add properties
        properties = [
            ("Modern Luxury Apartment", "Residential", "London, Kensington", 650000, 2, "Parking, Gym, Concierge"),
            ("Spacious Family Home", "Residential", "Manchester, City Centre", 425000, 4, "Garden, Garage"),
            ("Prime Office Space", "Commercial", "Birmingham", 250000, 0, "High-speed internet, Conference room"),
            ("Cozy Riverside Cottage", "Residential", "Cambridge", 380000, 2, "Garden, River view"),
            ("Retail Unit", "Commercial", "Leeds", 180000, 0, "High foot traffic"),
            ("Student Studio", "Rental", "Nottingham", 950, 1, "Furnished, WiFi"),
            ("Beachfront Villa", "Residential", "Brighton", 895000, 5, "Sea view, Pool"),
        ]
        
        for title, ptype, location, price, beds, amenities in properties:
            self.execute_query("""
                INSERT INTO Properties (Title, PropertyType, Location, Price, Bedrooms, Amenities, AddedBy, AddedDate, IsAvailable)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (title, ptype, location, price, beds, amenities, admin_id, datetime.now(), 1))
        
        print("Database seeded!")