#!/usr/bin/env python3
"""Test script to verify scale is working"""

import sys
import time
sys.path.append('/usr/local/bin')

from scale_reader import create_scale_reader

# Configuration from your config.json
config = {
    'type': 'serial',
    'port': '/dev/ttyUSB1',
    'baudrate': 9600,
    'protocol': 'ascii_generic',
    'timeout': 1.0
}

print(f"Creating scale reader with config: {config}")
scale = create_scale_reader(config)

if not scale:
    print("ERROR: Failed to create scale reader")
    sys.exit(1)

print(f"Scale created: {scale}")
print("Attempting to read weight (10 attempts)...")
print("-" * 50)

for i in range(10):
    try:
        reading = scale.read()
        if reading:
            print(f"Reading {i+1}: {reading.weight:.3f} {reading.unit.value} (stable: {reading.stable})")
        else:
            print(f"Reading {i+1}: No data")
    except Exception as e:
        print(f"Reading {i+1}: ERROR - {e}")

    time.sleep(0.5)

print("-" * 50)
print("Test complete")
scale.close()
