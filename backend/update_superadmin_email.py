from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg://kopiku:kopiku@localhost:5432/kopiku', connect_args={'options': '-c timezone=UTC'})
with engine.connect() as conn:
    # Update email to proper format
    conn.execute(text("UPDATE users SET email = 'jazil@kopiku.local' WHERE email = 'jazil'"))
    conn.commit()
    print("Updated email to jazil@kopiku.local")
    
    # Verify
    result = conn.execute(text("SELECT id, email, role FROM users WHERE email = 'jazil@kopiku.local'"))
    for row in result:
        print(f"User: {row}")