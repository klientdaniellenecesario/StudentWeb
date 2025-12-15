import sqlite3
import os

DB_NAME = "school.db"

def get_db():
    """Return a connection to the database."""
    return sqlite3.connect(DB_NAME)

def init_db():
    """Initialize the database, creating tables if they don't exist and adding the photo column if missing."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idno TEXT UNIQUE NOT NULL,
            lastname TEXT NOT NULL,
            firstname TEXT NOT NULL,
            course TEXT,
            level TEXT
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            time_in TEXT,
            date TEXT,
            FOREIGN KEY(student_id) REFERENCES students(id)
        );
    """)

    cursor.execute("PRAGMA table_info(students);")
    columns = [col[1] for col in cursor.fetchall()]
    if "photo" not in columns:
        cursor.execute("ALTER TABLE students ADD COLUMN photo TEXT;")
        print("Added 'photo' column to students table.")

    conn.commit()
    conn.close()
