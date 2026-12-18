import psycopg

# Try connecting to default 'postgres' database first
try:
    conn = psycopg.connect('postgresql://postgres:postgres@localhost:5432/postgres')
    print("Connected to 'postgres' database with postgres:postgres")
    cur = conn.cursor()
    cur.execute("SELECT datname FROM pg_database ORDER BY datname")
    dbs = cur.fetchall()
    print("Databases:", [d[0] for d in dbs])
    conn.close()
except Exception as e:
    print(f"Failed to connect to 'postgres' db: {e}")

# Try without password (trust)
try:
    conn = psycopg.connect('postgresql://postgres@localhost:5432/postgres')
    print("Connected to 'postgres' database without password")
    cur = conn.cursor()
    cur.execute("SELECT datname FROM pg_database ORDER BY datname")
    dbs = cur.fetchall()
    print("Databases:", [d[0] for d in dbs])
    conn.close()
except Exception as e:
    print(f"Failed to connect without password: {e}")