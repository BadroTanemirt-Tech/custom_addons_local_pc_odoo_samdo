from odoo import api, SUPERUSER_ID


def post_init_hook(cr, registry):
    env = api.Environment(cr, SUPERUSER_ID, {})
    query = "SELECT id, product_internal_reference FROM purchase_order_line WHERE product_internal_reference IS NOT NULL"
    cr.execute(query)
    for line_id, raw_ref in cr.fetchall():
        if not raw_ref:
            continue
        cr.execute(
            "SELECT id FROM product_product WHERE default_code = %s LIMIT 1",
            (raw_ref,),
        )
        product = cr.fetchone()
        if product:
            cr.execute(
                "UPDATE purchase_order_line SET product_internal_reference_id = %s WHERE id = %s",
                (product[0], line_id),
            )
