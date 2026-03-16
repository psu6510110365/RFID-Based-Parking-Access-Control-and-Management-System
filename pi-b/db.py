import psycopg2

DB_CONFIG = {
    "host": "192.168.1.100",
    "database": "parking_system",
    "user": "parking_user",
    "password": "phurich"
}

def get_db():
    return psycopg2.connect(**DB_CONFIG)