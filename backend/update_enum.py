from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg://kopiku:kopiku@localhost:5432/kopiku', connect_args={'options': '-c timezone=UTC'})
with engine.connect() as conn:
    conn.execute(text("ALTER TYPE role ADD VALUE IF NOT EXISTS 'super_admin'"))
    conn.commit()
    print('Enum updated successfully')