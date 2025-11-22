#!/usr/bin/env python3
"""Update station binding to current POS session"""

import xmlrpc.client

# Odoo connection
url = 'http://localhost:8069'
db = 'test1'
username = 'admin'
password = 'admin'

# Login
common = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/common')
uid = common.authenticate(db, username, password, {})

if not uid:
    print("Authentication failed!")
    exit(1)

print(f"Authenticated as user ID: {uid}")

# Connect to object endpoint
models = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/object')

# Get current open session
sessions = models.execute_kw(db, uid, password,
    'pos.session', 'search_read',
    [[['state', '=', 'opened']]],
    {'fields': ['id', 'name', 'config_id'], 'limit': 1}
)

if not sessions:
    print("No open POS session found!")
    exit(1)

current_session = sessions[0]
print(f"Current open session: {current_session['name']} (ID: {current_session['id']})")

# Get station
stations = models.execute_kw(db, uid, password,
    'pos.hardware.station', 'search_read',
    [[['id', '=', 1]]],
    {'fields': ['id', 'name', 'session_binding_id']}
)

if not stations:
    print("Station not found!")
    exit(1)

station = stations[0]
old_binding = station['session_binding_id']
print(f"Station: {station['name']}")
print(f"Old binding: {old_binding}")

# Update binding
result = models.execute_kw(db, uid, password,
    'pos.hardware.station', 'write',
    [[station['id']], {'session_binding_id': current_session['id']}]
)

print(f"✓ Updated station binding to session {current_session['id']} ({current_session['name']})")
print(f"Result: {result}")
