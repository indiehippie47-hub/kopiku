from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# Login as superadmin jazil
login = client.post('/api/auth/login', json={
    'email': 'jazil@kopiku.local',
    'password': 'mubarak'
})
token = login.json()['access_token']
headers = {'Authorization': 'Bearer ' + token}

# Test super_admin endpoints
print('=== Dashboard Stats ===')
resp = client.get('/api/admin/dashboard/stats', headers=headers)
print(resp.status_code, resp.json())

print()
print('=== All Ownership Claims ===')
resp = client.get('/api/admin/ownership-claims', headers=headers)
data = resp.json()
print(resp.status_code, 'total:', data['total'])

print()
print('=== Audit Logs ===')
resp = client.get('/api/admin/audit-logs', headers=headers)
data = resp.json()
print(resp.status_code, 'total:', data['total'])

print()
print('=== Transfer Ownership Test ===')
# Test ownership transfer
resp = client.post('/api/admin/ownership/transfer', params={
    'warkop_id': 14,
    'new_owner_id': 15,
    'alasan': 'Test transfer by superadmin jazil'
}, headers=headers)
print(resp.status_code, resp.json())