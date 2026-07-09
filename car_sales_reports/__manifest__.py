{
    'name': 'Car Sales & Financial Reports',
    'version': '18.0.1.0',
    'summary': 'Provides specialized sales and profitability reports for the car parts business.',
    'category': 'Reporting',
    'author': 'Badreddine',
    'depends': ['sale_management', 'om_account_accountant', 'car_management', 'custom_contact_type'],
    'data': [
        'security/ir.model.access.csv',
        'views/report_wizard_views.xml',
        'views/report_menu.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}