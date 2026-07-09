{
    'name': 'CRM Product On Hold',
    'version': '18.0.1.0.0',
    'category': 'CRM',
    'summary': 'Manage product requests on hold from CRM customer needs and create products when opportunities are won.',
    'description': 'Isolates product on hold logic into a dedicated module for CRM customer needs that creates product records when opportunities are won.',
    'depends': ['crm', 'product', 'stock', 'custom_contact_type', 'product_custom_fields', 'import_spare_parts'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_template_inherit.xml',
        'views/crm_lead_inherit.xml',
        'views/product_on_hold_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
