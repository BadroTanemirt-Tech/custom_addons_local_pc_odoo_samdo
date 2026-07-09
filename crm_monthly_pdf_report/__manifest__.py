{
    'name': 'CRM Monthly PDF Report',
    'version': '18.0.1.0.0',
    'category': 'CRM',
    'summary': 'Automated Monthly CRM & Sales PDF Report Generation',
    'description': '''
        This module generates comprehensive monthly CRM & Sales PDF reports
        with detailed statistics on:
        - Contact metrics and lead sources
        - Brand inquiries and opportunities
        - Sales performance by brand and salesperson
        - Conversion rates and financial data
        - Lost opportunities analysis
    ''',
    'author': 'Douaa',
    'license': 'LGPL-3',
    'depends': [
        'crm',
        'sale',
        'web',
    ],
    'data': [
        'security/ir.model.access.csv',
        'reports/crm_monthly_report.xml',
        'views/crm_actions.xml',
        'views/report_wizard_view.xml',
        'views/report_menu.xml',          # <-- Moved to the bottom!
    ],
    'assets': {
        'web.assets_backend': [
            'crm_monthly_pdf_report/static/src/js/crm_report_button.js',
        ],
    },
    'installable': True,
    'auto_install': False,
    'application': False,
}
