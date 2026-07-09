{
    'name': 'Import Spare Parts',
    'version': '18.0.0.1.0',
    'category': 'Inventory/Inventory',
    'summary': 'Adds master name to products and compatibility features.',
    'description': """
This module adds a master name concept to products and allows importing them.
It also integrates with product compatibility module.
    """,
    'author': 'Badreddine',
    'depends': ['product','base_import','product_compatibility'],
    'data': [
        'security/spare_part_security.xml',
        'security/ir.model.access.csv',
        'views/product_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}