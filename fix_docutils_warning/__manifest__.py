{
    'name': 'Fix Docutils Deprecation Warning',
    'version': '18.0.1.0',
    'category': 'Technical',
    'summary': 'Fix docutils traverse() deprecation warning',
    'description': """
        This module fixes the deprecation warning in ir_module.py
        by replacing traverse() with findall() in MyFilterMessages class.
    """,
    'depends': ['base'],
    'author': 'Internal',
    'auto_install': False,
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}

