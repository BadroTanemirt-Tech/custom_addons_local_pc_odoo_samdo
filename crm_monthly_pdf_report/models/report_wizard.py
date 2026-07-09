from odoo import models, fields, api
from datetime import timedelta
from dateutil.relativedelta import relativedelta


class CrmMonthlyReportWizard(models.TransientModel):
    _name = 'crm.monthly.report.wizard'
    _description = 'CRM Report Date Range Wizard'

    period_type = fields.Selection([
        ('month', 'By Month'),
        ('week', 'By Week'),
        ('range', 'Custom Range'),
    ], string='Period Type', default='month', required=True)

    month = fields.Date(
        string='Month',
        default=lambda self: fields.Date.today().replace(day=1),
        help="Pick any date within the month you want."
    )
    week_date = fields.Date(
        string='Week (any day in that week)',
        default=fields.Date.today,
    )
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')

    # --- مربعات الاختيار الجديدة للتحكم في التقرير ---
    show_key_metrics = fields.Boolean(string='Key Metrics', default=True)
    show_contacts = fields.Boolean(string='Contact Overall', default=True)
    show_brands = fields.Boolean(string='Overall Brand Inquiries', default=True)
    show_opportunity_overview = fields.Boolean(string='Overall Opportunity', default=True)
    show_pipeline = fields.Boolean(string='Stages & Waiting Responses', default=True)
    show_lost_reasons = fields.Boolean(string='Lost Reasons', default=True)
    show_sales_overview = fields.Boolean(string='Sales Overview & Financials', default=True)
    show_brand_performance = fields.Boolean(string='Sales Performance By Brand', default=True)
    show_salesperson = fields.Boolean(string='Performance By Salesperson', default=True)

    def _compute_range(self):
        self.ensure_one()
        if self.period_type == 'month':
            if not self.month:
                raise ValueError("Please select a month.")
            first_day = self.month.replace(day=1)
            last_day = first_day + relativedelta(months=1, days=-1)
            return first_day, last_day

        elif self.period_type == 'week':
            if not self.week_date:
                raise ValueError("Please select a date in the week.")
            start = self.week_date - timedelta(days=self.week_date.weekday())
            end = start + timedelta(days=6)
            return start, end

        elif self.period_type == 'range':
            if not self.date_from or not self.date_to:
                raise ValueError("Please select both From and To dates.")
            if self.date_from > self.date_to:
                raise ValueError("'From' date must be before 'To' date.")
            return self.date_from, self.date_to

    def action_print_report(self):
        self.ensure_one()
        date_from, date_to = self._compute_range()

        # نمرر اختيارات المستخدم إلى التقرير
        data = {
            'date_from': fields.Date.to_string(date_from),
            'date_to': fields.Date.to_string(date_to),
            'show_key_metrics': self.show_key_metrics,
            'show_contacts': self.show_contacts,
            'show_brands': self.show_brands,
            'show_opportunity_overview': self.show_opportunity_overview,
            'show_pipeline': self.show_pipeline,
            'show_lost_reasons': self.show_lost_reasons,
            'show_sales_overview': self.show_sales_overview,
            'show_brand_performance': self.show_brand_performance,
            'show_salesperson': self.show_salesperson,
        }

        return self.env.ref('crm_monthly_pdf_report.action_report_crm_monthly').report_action(
            self, data=data
        )