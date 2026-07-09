{
    'name': 'Country Priority Override',
    'version': '1.0',
    'category': 'Localization',
    'summary': 'Keep 3 countries always on top in dropdowns',
    'depends': ['base'],
    
    'installable': True,
    'auto_install': False,


   
    'post_init_hook': 'set_priority_countries',
    'license': 'LGPL-3',


}