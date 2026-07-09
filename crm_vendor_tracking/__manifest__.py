{
    'name': 'CRM Vendor Tracking',
    'version': '18.0.1.0',
    'category': 'CRM',
    'summary': 'Track vendor interactions for customer needs in CRM leads',
    'depends': ['base', 'crm', 'mail', 'custom_contact_type'],
    'author': 'badreddine Kahoul',
    'data': [
        'security/vendor_tracking_security.xml',
        'security/ir.model.access.csv',
        'views/crm_vendor_tracking_views.xml',
        'views/crm_lead_view_inherit.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}

