#!/usr/bin/env python3
"""
Upgrade pos_hardware module via Odoo XML-RPC API
"""
import xmlrpc.client

# Configuration
url = 'http://localhost:8069'
db = 'pos_test2'
username = 'admin'
password = 'admin'  # Change if you use a different password

# Authenticate
common = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/common')
uid = common.authenticate(db, username, password, {})

if not uid:
    print("❌ Authentication failed. Check username/password.")
    exit(1)

print(f"✓ Authenticated as user ID: {uid}")

# Get models proxy
models = xmlrpc.client.ServerProxy(f'{url}/xmlrpc/2/object')

# Find pos_hardware module
module_ids = models.execute_kw(
    db, uid, password,
    'ir.module.module', 'search',
    [[['name', '=', 'pos_hardware']]]
)

if not module_ids:
    print("❌ Module 'pos_hardware' not found")
    exit(1)

print(f"✓ Found module ID: {module_ids[0]}")

# Upgrade the module
try:
    result = models.execute_kw(
        db, uid, password,
        'ir.module.module', 'button_immediate_upgrade',
        [module_ids]
    )
    print("✓ Module upgrade initiated successfully!")
    print("\nWait a few seconds for Odoo to restart, then test:")
    print("  curl http://localhost:8069/pos/api/station/1/config")
except Exception as e:
    print(f"❌ Upgrade failed: {e}")
