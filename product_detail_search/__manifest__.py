{
    'name': 'Find Products in Pos and Stock using Reference',
    'version': '18.0.1.0.0',
    'category': 'Point of Sale',
    'summary': 'Find Products in Pos and Stock using Reference utilizes product'
               ' reference code to quickly identify and track items.',
    'description': 'Find Products in Pos and Stock using Reference in the POS'
                   ' and inventory modules brings numerous benefits to '
                   'retailers.It enhances operational efficiency, reduces '
                   'manual errors, improves customer service, and provides '
                   'valuable insights for better inventory management and '
                   'business decision-making.',
    'author': 'Cybrosys Techno Solutions',
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': "https://www.cybrosys.com",
    'depends': ['point_of_sale', 'stock'],
    'data': [
        'views/stock_views.xml'
    ],
    'images': [
        'static/description/banner.jpg',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'product_detail_search/static/src/css/pos.css',
            'product_detail_search/static/src/js/find_product_button.js',
            'product_detail_search/static/src/js/find_product.js',
            'product_detail_search/static/src/js/product_details.js',
            'product_detail_search/static/src/xml/find_product_screen_templates.xml',
            'product_detail_search/static/src/xml/product_details_templates.xml',
            'product_detail_search/static/src/xml/chrome_templates.xml',
        ],
        'web.assets_backend': [
            'product_detail_search/static/src/css/reference.css',  # تغيير من barcode.css إلى reference.css
            'product_detail_search/static/src/js/dashboard.js',
            'product_detail_search/static/src/xml/dashboard_templates.xml',
        ],
    },
    'license': 'LGPL-3',
    'installable': True,
    'application': True,
    'auto_install': False,
}