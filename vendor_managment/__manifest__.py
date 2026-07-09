{
    'name': 'Vendor Management',
    'version': '18.0.1.0',
    'category': 'Sales',
    'summary': 'Manage vendors and vendor companies',
    'depends': ['base', 'crm', 'mail', 'car_management'],
    'author': 'badreddine',
    'data': [
        'security/vendor_list_security.xml',
        'security/ir.model.access.csv',
        'data/vendor_migration.xml',
        'views/vendor_company_views.xml',
        'views/vendor_list_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'LGPL-3',
}
