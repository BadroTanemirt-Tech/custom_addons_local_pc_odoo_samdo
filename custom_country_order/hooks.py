from odoo import api, SUPERUSER_ID

def set_priority_countries(env):
    # Top 3 countries with their sequence
    mapping = {
        'KW': 6,  # Kuwait
        'QA': 5,  # Qatar
        'OM': 4,  # Oman
        'BH': 3,  # Bahrain 
        'SA': 2,  # Saudi Arabia
        'AE': 1,  # United Arab Emirates
    }
    for code, seq in mapping.items():
        country = env['res.country'].search([('code', '=', code)], limit=1)
        if country:
            country.is_priority = True
            country.priority_sequence = seq