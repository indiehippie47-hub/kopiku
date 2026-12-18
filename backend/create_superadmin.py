from sqlalchemy import create_engine, text
from app.security import hash_password

engine = create_engine('postgresql+psycopg://kopiku:kopiku@localhost:5432/kopiku', connect_args={'options': '-c timezone=UTC'})
with engine.connect() as conn:
    # Check if user exists
    result = conn.execute(text("SELECT id, email, role FROM users WHERE email = 'jazil'"))
    user = result.fetchone()
    if user:
        print(f'User exists: {user}')
        # Update to super_admin
        conn.execute(text("UPDATE users SET role = 'super_admin' WHERE email = 'jazil'"))
        conn.commit()
        print('Updated to super_admin')
    else:
        # Create new superadmin
        pw_hash = hash_password('mubarak')
        conn.execute(
            text("INSERT INTO users (name, email, password_hash, role, is_active, created_at) VALUES ('Jazil SuperAdmin', 'jazil', :pw, 'super_admin', true, NOW())"),
            {'pw': pw_hash}
        )
        conn.commit()
        print('Created new superadmin jazil with password mubarak')