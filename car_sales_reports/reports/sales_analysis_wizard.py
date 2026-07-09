from odoo import models, fields, api, _

class SalesAnalysisWizard(models.TransientModel):
    _name = 'sales.analysis.wizard'
    _description = 'Sales Analysis Report Wizard'

    date_from = fields.Date(string='From Date', required=True, default=lambda self: fields.Date.start_of(fields.Date.context_today(self), granularity='month'))
    date_to = fields.Date(string='To Date', required=True, default=fields.Date.today)
    brand_ids = fields.Many2many('car.brand', string='Car Brands (Optional)')
    report_type = fields.Selection([
        ('sales_by_model', 'Sales by Car Model'),
        ('best_selling_parts', 'Best Selling Parts'),
        ('profit_by_brand', 'Profitability by Car Brand')
    ], string='Report Type', required=True, default='sales_by_model')

    report_html = fields.Html(string='Report', readonly=True)

    def generate_report(self):
        self.ensure_one()
        html_report = ""
        if self.report_type == 'sales_by_model':
            html_report = self._generate_sales_by_model_report()
        elif self.report_type == 'best_selling_parts':
            html_report = self._generate_best_selling_parts_report()
        elif self.report_type == 'profit_by_brand':
            html_report = self._generate_profit_by_brand_report()
        
        self.report_html = html_report
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Analysis Report'),
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def _get_base_sales_domain(self):
        domain = [
            ('order_id.state', 'in', ['sale', 'done']),
            ('order_id.date_order', '>=', self.date_from),
            ('order_id.date_order', '<=', self.date_to),
            ('invoice_lines', '!=', False)
        ]
        return domain

    def _generate_sales_by_model_report(self):
        domain = self._get_base_sales_domain()
        order_lines = self.env['sale.order.line'].search(domain)

        sales_data = {}
        for line in order_lines:
            invoice_line = line.invoice_lines[0]
            car = invoice_line.move_id.selected_customer_car_id

            if not car:
                continue
            if self.brand_ids and car.brand_id.id not in self.brand_ids.ids:
                continue

            brand_name = car.brand_id.name or 'N/A'
            model_name = car.model_id.name or 'N/A'

            key = (brand_name, model_name)
            if key not in sales_data:
                sales_data[key] = {'qty': 0, 'total': 0}

            sales_data[key]['qty'] += line.product_uom_qty
            sales_data[key]['total'] += line.price_subtotal

        html = "<table class='table table-sm table-striped'><thead><tr><th>Car Brand</th><th>Car Model</th><th>Total Qty Sold</th><th>Total Sales</th></tr></thead><tbody>"
        if not sales_data:
            html += "<tr><td colspan='4' class='text-center'>No data found.</td></tr>"
        sorted_sales_data = sorted(sales_data.items(), key=lambda item: (item[0][0], item[0][1]))

        for (brand, model), data in sorted_sales_data:
            html += f"<tr><td>{brand}</td><td>{model}</td><td>{data['qty']}</td><td>{data['total']:.2f}</td></tr>"

        return html + "</tbody></table>"

    def _generate_best_selling_parts_report(self):
        domain = self._get_base_sales_domain()
        read_group_result = self.env['sale.order.line'].read_group(
            domain,
            fields=['product_uom_qty', 'price_subtotal'],
            groupby=['product_id'],
            orderby='product_uom_qty DESC',
            lazy=False
        )
        html = "<table class='table table-sm table-striped'><thead><tr><th>Product</th><th>Total Qty Sold</th><th>Total Sales</th></tr></thead><tbody>"
        if not read_group_result:
            html += "<tr><td colspan='3' class='text-center'>No data found.</td></tr>"
        for res in read_group_result:
            product = res.get('product_id', (0, 'N/A'))[1]
            html += f"<tr><td>{product}</td><td>{res['product_uom_qty']}</td><td>{res['price_subtotal']:.2f}</td></tr>"
        return html + "</tbody></table>"

    def _generate_profit_by_brand_report(self):
        # NOTE: This report is based on Invoiced sales for accuracy.
        domain = [
            ('move_id.state', '=', 'posted'),
            ('move_id.move_type', '=', 'out_invoice'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('move_id.selected_customer_car_id', '!=', False),
            ('product_id', '!=', False),
        ]
        if self.brand_ids:
            domain.append(('car_brand_id', 'in', self.brand_ids.ids))
            
        invoiced_lines = self.env['account.move.line'].search(domain)
        
        profit_data = {}
        for line in invoiced_lines:
            brand_name = line.move_id.selected_customer_car_id.brand_id.name
            if brand_name not in profit_data:
                profit_data[brand_name] = {'revenue': 0, 'cost': 0}
            
            profit_data[brand_name]['revenue'] += line.price_subtotal
            cost = line.product_id.with_context(to_date=line.move_id.invoice_date, company_id=line.move_id.company_id.id).standard_price
            profit_data[brand_name]['cost'] += cost * line.quantity
            
        html = "<table class='table table-sm table-striped'><thead><tr><th>Car Brand</th><th>Total Revenue</th><th>Total Cost</th><th>Gross Profit</th><th>Margin</th></tr></thead><tbody>"
        if not profit_data:
            html += "<tr><td colspan='5' class='text-center'>No invoiced data found.</td></tr>"
        for brand, data in profit_data.items():
            profit = data['revenue'] - data['cost']
            margin = (profit / data['revenue'] * 100) if data['revenue'] else 0
            html += f"<tr><td>{brand}</td><td>{data['revenue']:.2f}</td><td>{data['cost']:.2f}</td><td>{profit:.2f}</td><td>{margin:.2f}%</td></tr>"
        return html + "</tbody></table>"