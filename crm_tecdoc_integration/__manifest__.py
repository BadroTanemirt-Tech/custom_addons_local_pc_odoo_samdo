{
    'name': 'TecDoc CRM Integration',
    'version': '18.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Search vehicle parts via TecDoc Pegasus 3.0 directly from CRM',
    'description': """
        Integrates TecDoc API with Odoo CRM.
        - Smart Caching (Local DB First) to save Tokens.
        - Decoupled Data Storage (Text-based) to prevent data loss.
        - Lazy Product Creation.
    """,
    'author': 'Badreddine Kahoul',
    'depends': ['base', 'crm', 'product', 'sale_management', 'car_management'],
    'data': [
        'security/crm_tecdoc_security.xml',
        'security/ir.model.access.csv',
        'views/res_config_settings_views.xml',
        'views/tecdoc_cache_views.xml',
        'views/crm_lead_views.xml',
        'wizard/tecdoc_search_wizard_views.xml',
    ],
    'external_dependencies': {
        'python': ['requests[socks]','PySocks']},    
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}