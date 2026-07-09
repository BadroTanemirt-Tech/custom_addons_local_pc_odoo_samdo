{
    'name': 'Spare Parts Data Management & AI Analysis',
    'version': '18.0.1.0',
    'category': 'Inventory',
    'summary': 'Centralize spare parts data from vendor Excel files',
    'depends': ['stock', 'vendor_managment', 'product_custom_fields'],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/menus.xml',
        'views/spare_record_views.xml',
        'views/input_file_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
    'external_dependencies': {
        'python': ['openpyxl'],
    },
}