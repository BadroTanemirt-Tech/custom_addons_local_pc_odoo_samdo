{
    'name': 'Referral Management',
    'version': '1.0',
    'category': 'Sales',
    'summary': 'Manage referrals in Contacts and CRM',
    'description': 'This module adds referral functionality to Contacts and CRM.',
    'author': 'badreddine',
    'depends': ['base', 'contacts', 'crm','custom_contact_type'],
    'data': [
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
        'views/crm_lead_views.xml',
        'views/menu.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}