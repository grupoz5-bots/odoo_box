# -*- coding: utf-8 -*-
{
    'name': 'POS Hardware Integration',
    'version': '18.0.1.0.5',
    'category': 'Point of Sale',
    'summary': 'Multi-Station POS Hardware Management with PyWebDriver',
    'description': """
POS Hardware Integration - PyWebDriver Multi-Station Solution
==============================================================

A POSBox-alternative solution for managing receipt printers and weight scales
across multiple POS stations using PyWebDriver.

Key Features:
-------------
* Multi-station hardware management (2-5 stations)
* ESC/POS receipt printer support (3nStar, Epson, generic ESC/POS)
* Weight scale support (USB HID, RS-232)
* Real-time device status monitoring
* Webhook-based event system
* FIFO print job queue (no priority override)
* Cross-station transaction prevention
* Session binding to prevent multi-station use
* Raw ESC/POS byte generation (no templates)

Technical Stack:
----------------
* PyWebDriver for station-side hardware control
* REST API for configuration and job management
* Webhooks for real-time updates (weight, status, errors)
* Base64-encoded ESC/POS commands for receipts
* UUID-based webhook deduplication
    """,
    'author': 'Your Organization',
    'website': 'https://www.example.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'point_of_sale',
        'web',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/hardware_station_views.xml',
        'views/hardware_device_views.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'pos_hardware/static/css/pos_hardware.css',
            'pos_hardware/static/js/pos_hardware_client.js',
            'pos_hardware/static/xml/pos_hardware.xml',
        ],
    },
    # 'external_dependencies': {
    #     'python': [
    #         'escpos',  # python-escpos for ESC/POS byte generation
    #     ],
    # },
    'installable': True,
    'application': False,
    'auto_install': False,
}
