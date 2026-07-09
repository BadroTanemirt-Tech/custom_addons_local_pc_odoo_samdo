{
    'name': "Product Custom Fields (OEM, GPN)",
    'summary': "Adds new OEM and GPN fields to the product form.",
    'version': '18.0.0.3.0',
    'category': 'Inventory/Inventory',
    'author': "Badreddine",
    'depends': ['product', 'account', 'import_spare_parts', 'product_brand_inventory', 'product_compatibility'],
    'data': [
        'views/product_template_views.xml',
        'views/product_template_list_inherit.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}