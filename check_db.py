# check_db.py
import sqlite3

conn = sqlite3.connect("homefinder.db")
cursor = conn.cursor()

# Check users
cursor.execute("SELECT UserID, Email, Role, IsActive FROM Users")
users = cursor.fetchall()

print("Users in database:")
for user in users:
    print(f"  ID: {user[0]}, Email: {user[1]}, Role: {user[2]}, Active: {user[3]}")

conn.close()