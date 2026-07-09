{
    'name': 'Product Car Compatibility',
    'version': '1.2',
    'category': 'Inventory',
    'summary': 'Link products to compatible cars and import products with compatibility and quantity.',
    'author': 'Badreddine',
    'depends': ['product', 'stock', 'car_management'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}