{
    'name': 'Sale Order Product Reference',
    'version': '1.2',
    'summary': 'Add Reference field in Sale Order Lines to auto-select Product',
    'category': 'Sales/CRM',
    'author': 'badreddine',
    'depends': ['sale','crm', 'om_account_accountant','sale_management','product', 'custom_contact_type', 'car_management','car_validation_enhancements'],
    'data': [
        #'security/ir.model.access.csv',
        'views/sale_order_line_view.xml',
        'views/account_move_view.xml',
        'views/sale_order_view.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}