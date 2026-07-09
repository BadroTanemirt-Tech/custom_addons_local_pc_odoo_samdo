{
    'name': 'Custom Version Controller',
    'version': '18.0.1.0.0',
    'category': 'Tools',
    'summary': 'Manage and display application versions with changelog',
    'author': 'Your Company',
    'depends': ['base', 'web'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/version_release_wizard_views.xml',
        'views/version_history_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'custom_version_controller/static/src/js/version_display.js',
            'custom_version_controller/static/src/xml/version_display.xml',
        ],
    },
    'installable': True,
    'auto_install': False,
    'application': False,
    'license': 'LGPL-3',

}
