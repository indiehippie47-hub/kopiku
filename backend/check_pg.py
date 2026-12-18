import psycopg

conn = psycopg.connect('postgresql://postgres:postgres@localhost:5432/kopiku')
cur = conn.cursor()

cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name")
tables = cur.fetchall()

print("=== TABEL PostgreSQL (database kopiku) ===")
for t in tables:
    print(f"  {t[0]}")
    cur.execute(f"SELECT COUNT(*) FROM {t[0]}")
    cnt = cur.fetchone()[0]
    print(f"    rows: {cnt}")

conn.close()