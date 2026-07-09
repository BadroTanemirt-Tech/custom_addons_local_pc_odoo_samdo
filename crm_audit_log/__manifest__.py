{
    'name': 'CRM Audit Log',
    'version': '18.0.1.0.0',
    'category': 'CRM',
    'summary': 'Track all create, update, delete and access operations on CRM records',
    'description': """
CRM Audit Log
=============
This module tracks all operations performed on CRM records:
* Create operations - Who created which opportunity/lead
* Update operations - Who modified which fields and when
* Delete operations - Who deleted which records
* Access operations - Who viewed which records

Features:
---------
* Complete audit trail for all CRM activities
* Track field-level changes with old and new values
* User and timestamp tracking
* Search and filter capabilities
* Detailed log view with all changes
    """,
    'depends': ['base', 'crm', 'mail'],
    'author': 'badreddine',
    'data': [
        'security/crm_audit_log_security.xml',
        'security/ir.model.access.csv',
        'views/crm_audit_log_views.xml',
        'views/crm_lead_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}

