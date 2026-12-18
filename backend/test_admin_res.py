from fastapi.testclient import TestClient
from app.main import app
from datetime import date, timedelta

client = TestClient(app)

# Login as admin
login = client.post('/api/auth/login', json={
    'email': 'admin@kopiku.local',
    'password': 'ChangeMe-Admin-123'
})
token = login.json()['access_token']
headers = {'Authorization': 'Bearer ' + token}

# Login as user to create a reservation
login2 = client.post('/api/auth/login', json={
    'email': 'testimport@example.com',
    'password': 'password123'
})
print('Login user:', login2.status_code)
user_token = login2.json()['access_token']
user_headers = {'Authorization': 'Bearer ' + user_token}

# Get a warkop that has reservations enabled
warkop_list = client.get('/api/warkop', params={'limit': 20}).json()['items']
for w in warkop_list:
    if w.get('terima_reservasi') and w.get('jumlah_meja', 0) > 0:
        warkop = w
        break
else:
    warkop = warkop_list[0]
    
print('Warkop:', warkop['id'], warkop['nama'], 'terima_reservasi:', warkop.get('terima_reservasi'), 'jumlah_meja:', warkop.get('jumlah_meja'))

# Create reservation at a different time
tomorrow = date.today() + timedelta(days=1)
resp = client.post('/api/warkop/' + str(warkop['id']) + '/reservations', headers=user_headers, json={
    'tanggal': str(tomorrow), 'jam': '14:00', 'jumlah_orang': 2
})
print('Create reservation:', resp.status_code, resp.json())

# Now try to confirm as admin
if resp.status_code == 201:
    res_id = resp.json()['id']
    resp2 = client.post('/api/merchant/reservations/' + str(res_id) + '/status', headers=headers, json={'status': 'confirmed'})
    print('Confirm as admin:', resp2.status_code, resp2.json())
else:
    print("Failed to create reservation")