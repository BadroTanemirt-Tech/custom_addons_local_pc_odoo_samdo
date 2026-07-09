{
    'name': 'User Log Details',
    'version': '18.0.1.0.0',
    'category': 'Extra Tools',
    'summary': 'Login user details & IP Address.',
    'description': """This module captures and stores user login details,
    including username, login date and IP address, providing a comprehensive
    record of user login activities.""",
    'author': 'Cybrosys Techno Solutions',
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': "https://www.cybrosys.com",
    'depends': ['base'],
    'data': [
        'security/ir.model.access.csv',
        'views/login_detail_views.xml'
    ],
    'images': ['static/description/banner.jpg'],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
