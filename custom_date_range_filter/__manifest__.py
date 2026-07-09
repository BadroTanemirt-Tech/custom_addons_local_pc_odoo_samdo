{
    'name': 'Custom Date Range Filter',
    'version': '18.0.1.0.0',
    'depends': ['base', 'web', 'crm'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/date_range_wizard_view.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'custom_date_range_filter/static/src/js/control_panel_patch.js',
            'custom_date_range_filter/static/src/xml/control_panel_patch.xml',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}