from odoo import models, fields, api
from datetime import datetime, timedelta, time
from collections import defaultdict
import logging

import base64
import io
import matplotlib
# CRITICAL: 'Agg' prevents matplotlib from trying to open a popup window on your server!
matplotlib.use('Agg') 
import matplotlib.pyplot as plt

_logger = logging.getLogger(__name__)


class CRMMonthlyReportTemplate(models.AbstractModel):
    """Abstract Model to gather and prepare CRM monthly report data"""
    
    _name = 'report.crm_monthly_pdf_report.monthly_report_template'
    _description = 'CRM Monthly Report Template'

    # --- حارس قاعدة البيانات: يمنع الموظف من سحب بيانات زملائه ---
    def _get_security_domain(self, user_field='user_id'):
        """Check user access rights and filter data accordingly."""
        is_sales_manager = self.env.user.has_group('sales_team.group_sale_manager')
        is_system_admin = self.env.user.has_group('base.group_system')
        
        if is_sales_manager or is_system_admin:
            return [] # المدير يرى كل البيانات
            
        return [(user_field, '=', self.env.uid)] # الموظف يرى بياناته فقط

    @api.model
    def _get_report_values(self, docids, data=None):
        if data is None:
            data = {}

        if 'form' in data:
            data = data['form']

        if data.get('date_from') and data.get('date_to'):
            first_day = fields.Date.from_string(data['date_from'])
            last_day = fields.Date.from_string(data['date_to'])
        else:
            today = fields.Date.today()
            first_day = today.replace(day=1)
            if today.month == 12:
                last_day = first_day.replace(year=first_day.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                last_day = first_day.replace(month=first_day.month + 1, day=1) - timedelta(days=1)

        start_dt = datetime.combine(first_day, time.min).strftime('%Y-%m-%d %H:%M:%S')
        end_dt = datetime.combine(last_day, time.max).strftime('%Y-%m-%d %H:%M:%S')

        period_length = (last_day - first_day).days + 1
        prev_last = first_day - timedelta(days=1)
        prev_first = prev_last - timedelta(days=period_length - 1)
        
        prev_start_dt = datetime.combine(prev_first, time.min).strftime('%Y-%m-%d %H:%M:%S')
        prev_end_dt = datetime.combine(prev_last, time.max).strftime('%Y-%m-%d %H:%M:%S')

        is_manager = self.env.user.has_group('sales_team.group_sale_manager') or self.env.user.has_group('base.group_system')
        
        current_login = self.env.user.login.lower() if self.env.user.login else ''
        current_name = self.env.user.name.lower() if self.env.user.name else ''
        login_username = current_login.split('@')[0] if '@' in current_login else current_login
        
        is_samdo_admin = login_username == 'samdo' or current_name == 'samdo'
        is_root_admin = self.env.user.id == 1 or self.env.user.has_group('base.group_system')
        
        # ربط الصلاحيات المالية باختيار المستخدم من النافذة
        user_can_see_financials = is_samdo_admin or is_root_admin
        show_financials_final = user_can_see_financials and data.get('show_sales_overview', True)

        report_data = {
            'is_manager': is_manager,
            'current_user_name': self.env.user.name,
            'company_name': self.env.company.name,
            'report_month': f"{first_day.strftime('%d %b %Y')} - {last_day.strftime('%d %b %Y')}",
            'report_date': fields.Date.today(),
            
            # تمرير خيارات المستخدم (أو إظهارها افتراضياً إذا لم تُمرر)
            'show_key_metrics': data.get('show_key_metrics', True),
            'show_contacts': data.get('show_contacts', True),
            'show_brands': data.get('show_brands', True),
            'show_opportunity_overview': data.get('show_opportunity_overview', True),
            'show_pipeline': data.get('show_pipeline', True),
            'show_lost_reasons': data.get('show_lost_reasons', True),
            'show_financials': show_financials_final,
            'show_brand_performance': data.get('show_brand_performance', True),
            'show_salesperson': data.get('show_salesperson', True) and is_manager,
            
            'contact_overall': self._get_contact_overall(start_dt, end_dt),
            'brand_inquiries': self._get_brand_inquiries(start_dt, end_dt),
            'overall_opportunity': self._get_overall_opportunity(start_dt, end_dt),
            'opportunity_stages': self._get_opportunity_stages(start_dt, end_dt),
            'waiting_for_response': self._get_waiting_for_response(start_dt, end_dt),
            'lost_opportunities': self._get_lost_opportunities(start_dt, end_dt),
            'sales_data': self._get_sales_data(start_dt, end_dt, prev_start_dt, prev_end_dt),
            'brand_performance': self._get_brand_performance(start_dt, end_dt),
            'salesperson_performance': self._get_salesperson_performance(start_dt, end_dt),
            
            # --- الدالة الخاصة بترتيب صناع جهات الاتصال ---
            'contact_creation_ranking': self._get_contact_creation_ranking(start_dt, end_dt),
            
            # 🟢 السطر الذي نسيته: الدالة الخاصة بأكثر 20 قطعة طلباً 🟢
            'top_part_numbers': self._get_top_part_numbers(start_dt, end_dt),
        }
        
        doc_model = self.env['crm.lead']
        docs = doc_model.browse(docids)
        
        return {
            'doc_ids': docids,
            'doc_model': doc_model._name,
            'docs': docs,
            'o': docs and docs[0] or doc_model,
            'doc': docs and docs[0] or doc_model,
            'report': report_data,
        }

    # --- MATPLOTLIB CHART GENERATOR ---
    def _generate_pie_chart(self, labels, sizes, title):
        """Creates a pie chart and returns it as a Base64 image string"""
        if not sizes or sum(sizes) == 0:
            return False
            
        fig, ax = plt.subplots(figsize=(7, 4))
        base_colors = ['#003DA5', '#CC0000', '#27AE60', '#E67E22', '#8E44AD', '#F1C40F', '#16A085', '#34495E', '#D35400', '#2980B9', '#C0392B', '#7F8C8D']
        colors = (base_colors * 3)[:len(sizes)]
 
        
        def my_autopct(pct):
            return ('%1.1f%%' % pct) if pct > 4 else ''
            
        wedges, texts, autotexts = ax.pie(
            sizes, 
            autopct=my_autopct, 
            startangle=90, 
            colors=colors,
            wedgeprops={'edgecolor': 'white', 'linewidth': 1},
            pctdistance=0.75
        )
        
        ax.axis('equal') 
        plt.title(title, pad=15, fontsize=12, fontweight='bold', color='#2c3e50')
        plt.setp(autotexts, size=9, weight="bold", color="white")
        
        ax.legend(wedges, labels,
                  title="Categories",
                  loc="center left",
                  bbox_to_anchor=(1, 0, 0.5, 1),
                  fontsize=8)
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', transparent=True)
        plt.close(fig)
        
        return base64.b64encode(buf.getvalue()).decode('utf-8')
    def _generate_bar_chart(self, labels, sizes, title):
        """Creates a bar chart and returns it as a Base64 image string"""
        if not sizes or sum(sizes) == 0:
            return False
            
        fig, ax = plt.subplots(figsize=(7, 3.5))
        base_colors = ['#003DA5', '#CC0000', '#27AE60', '#E67E22', '#8E44AD', '#F1C40F', '#16A085', '#34495E', '#D35400', '#2980B9', '#C0392B', '#7F8C8D']
        colors = (base_colors * 3)[:len(sizes)]
        
        bars = ax.bar(labels, sizes, color=colors, edgecolor='white', linewidth=1)
        
        # إخفاء الخطوط العلوية واليمنى لشكل أكثر احترافية
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        
        plt.title(title, pad=15, fontsize=12, fontweight='bold', color='#2c3e50')
        plt.xticks(rotation=25, ha='right', fontsize=9, fontweight='bold', color='#333333')
        plt.yticks(fontsize=9, color='#333333')
        
        # إضافة الرقم (Count) فوق كل عمود
        for bar in bars:
            height = bar.get_height()
            ax.annotate(f'{height}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3),  # رفع الرقم قليلاً
                        textcoords="offset points",
                        ha='center', va='bottom', fontsize=9, fontweight='bold')
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', transparent=True)
        plt.close(fig)
        
        return base64.b64encode(buf.getvalue()).decode('utf-8')

    def _get_opportunity_brand(self, opp):
        if opp.car_brand_id:
            return opp.car_brand_id.name
        if hasattr(opp, 'first_car_brand_id') and opp.first_car_brand_id:
            return opp.first_car_brand_id.name
        if hasattr(opp, 'selected_customer_car_id') and opp.selected_customer_car_id and opp.selected_customer_car_id.brand_id:
            return opp.selected_customer_car_id.brand_id.name
        return 'Other'

    def _get_opportunity_model(self, opp):
        if opp.car_model_id:
            return opp.car_model_id.name
        if hasattr(opp, 'first_car_model_id') and opp.first_car_model_id:
            return opp.first_car_model_id.name
        if hasattr(opp, 'selected_customer_car_id') and opp.selected_customer_car_id and opp.selected_customer_car_id.model_id:
            return opp.selected_customer_car_id.model_id.name
        return 'Other'

    def _get_opportunity_lost_reason(self, opp):
        if hasattr(opp, 'lost_reason_category_id') and opp.lost_reason_category_id:
            return opp.lost_reason_category_id.name
        if hasattr(opp, 'lost_reason_id') and opp.lost_reason_id:
            return opp.lost_reason_id.name
        if hasattr(opp, 'lost_reason') and opp.lost_reason:
            if isinstance(opp.lost_reason, str):
                return opp.lost_reason.replace('_', ' ').title()
            elif hasattr(opp.lost_reason, 'name'):
                return opp.lost_reason.name
        return 'Unknown'

    def _get_opportunity_part_nature(self, opp):
        if hasattr(opp, 'first_nature_of_the_part') and opp.first_nature_of_the_part:
            field = opp._fields['first_nature_of_the_part']
            selection_list = field.selection(opp) if callable(field.selection) else field.selection
            selection_dict = dict(selection_list)
            return selection_dict.get(opp.first_nature_of_the_part, opp.first_nature_of_the_part)
            
        if hasattr(opp, 'part_nature') and opp.part_nature:
            return opp.part_nature
        return 'None'

    def _get_opportunity_country(self, opp):
        if opp.country_id:
            return opp.country_id.name
        if hasattr(opp, 'mobile_country_id') and opp.mobile_country_id:
            return opp.mobile_country_id.name
        if opp.partner_id:
            if hasattr(opp.partner_id, 'custom_country') and opp.partner_id.custom_country:
                return opp.partner_id.custom_country.name
            if opp.partner_id.country_id:
                return opp.partner_id.country_id.name
            if hasattr(opp.partner_id, 'mobile_country_id') and opp.partner_id.mobile_country_id:
                return opp.partner_id.mobile_country_id.name
            if hasattr(opp.partner_id, 'phone_country_id') and opp.partner_id.phone_country_id:
                return opp.partner_id.phone_country_id.name
        return 'Unknown'

    def _get_contact_overall(self, date_from, date_to):
        PartnerObj = self.env['res.partner']
        
        # 1. فلتر التاريخ
        domain = [
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ]
        
        # 2. فلتر الصلاحيات (الاعتماد حصرياً على create_uid كما طلبت)
        is_manager = self.env.user.has_group('sales_team.group_sale_manager') or self.env.user.has_group('base.group_system')
        if not is_manager:
            # إذا لم يكن مديراً، اجلب فقط جهات الاتصال التي قام هو بإنشائها
            domain.append(('create_uid', '=', self.env.uid))
            
        partners = PartnerObj.search(domain)
        
        contact_types = defaultdict(int)
        total_contacts = len(partners)
        type_selections = dict(PartnerObj._fields['partner_custom_type'].selection) if 'partner_custom_type' in PartnerObj._fields else {}
        
        for partner in partners:
            if hasattr(partner, 'partner_custom_type') and partner.partner_custom_type:
                label = type_selections.get(partner.partner_custom_type, partner.partner_custom_type)
                contact_types[label] += 1
            else:
                contact_types['Not Set'] += 1
                
        lead_sources = defaultdict(int)
        for partner in partners:
            if hasattr(partner, 'contact_source') and partner.contact_source:
                source = partner.contact_source.name
            else:
                source = 'Unknown'
            lead_sources[source] += 1
            
        contact_type_data = []
        for ctype, count in sorted(contact_types.items(), key=lambda x: x[1], reverse=True):
            if ctype != 'Not Set':
                percentage = (count / total_contacts * 100) if total_contacts > 0 else 0
                contact_type_data.append({
                    'type': ctype, 
                    'count': count,
                    'percentage': round(percentage, 2)
                })
                
        lead_source_data = []
        for source, count in sorted(lead_sources.items(), key=lambda x: x[1], reverse=True):
            percentage = (count / total_contacts * 100) if total_contacts > 0 else 0
            lead_source_data.append({
                'name': source,
                'count': count,
                'percentage': round(percentage, 2)
            })

        contact_labels = [c['type'] for c in contact_type_data if c['count'] > 0]
        contact_sizes = [c['count'] for c in contact_type_data if c['count'] > 0]
        contact_pie = self._generate_pie_chart(contact_labels, contact_sizes, "Contact Types")

        return {
            'total_contacts': total_contacts,
            'contact_types': contact_type_data,
            'lead_sources': lead_source_data,
            'new_contacts_count': total_contacts,
            'pie_chart': contact_pie,
        }

    def _get_brand_inquiries(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        brands = defaultdict(lambda: {'count': 0, 'models': defaultdict(int)})
        all_models = defaultdict(int) # ← إضافة جديدة لجمع إحصائيات الموديلات
        
        for opp in opportunities:
            brand_name = self._get_opportunity_brand(opp)
            brands[brand_name]['count'] += 1
            model_name = self._get_opportunity_model(opp)
            if model_name and model_name != 'Other':
                brands[brand_name]['models'][model_name] += 1
                
                # ترتيب اسم الموديل ليكون واضحاً في الرسم البياني
                full_model_name = f"{brand_name} {model_name}" if not model_name.startswith(brand_name) else model_name
                all_models[full_model_name] += 1
        
        brand_data = []
        for brand, data in sorted(brands.items(), key=lambda x: x[1]['count'], reverse=True):
            models = [{'name': m, 'count': c} for m, c in sorted(data['models'].items(), key=lambda x: x[1], reverse=True)]
            brand_data.append({
                'name': brand,
                'count': data['count'],
                'models': models[:5] 
            })

        brand_labels = [b['name'] for b in brand_data[:7] if b['count'] > 0]
        brand_sizes = [b['count'] for b in brand_data[:7] if b['count'] > 0]
        brand_pie = self._generate_pie_chart(brand_labels, brand_sizes, "Top Brand Inquiries")

        # --- الإضافة الجديدة: توليد رسم بياني لأكثر 7 موديلات طلباً ---
        top_models = sorted(all_models.items(), key=lambda x: x[1], reverse=True)[:7]
        model_labels = [m[0] for m in top_models if m[1] > 0]
        model_sizes = [m[1] for m in top_models if m[1] > 0]
        models_pie = self._generate_pie_chart(model_labels, model_sizes, "Top Models Inquiries")

        return {
            'total_opportunities': len(opportunities),
            'brands': brand_data,
            'pie_chart': brand_pie,
            'models_pie_chart': models_pie, # إرجاع الرسم البياني الجديد للواجهة
        }

    def _get_overall_opportunity(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        countries = defaultdict(int)
        part_natures = defaultdict(int)
        
        for opp in opportunities:
            country = self._get_opportunity_country(opp)
            countries[country] += 1
            nature = self._get_opportunity_part_nature(opp)
            part_natures[nature] += 1
        
        country_data = sorted(countries.items(), key=lambda x: x[1], reverse=True)
        nature_data = sorted(part_natures.items(), key=lambda x: x[1], reverse=True)
        
        country_list = [{'name': c, 'count': cnt, 'percentage': round(cnt/len(opportunities)*100, 1) if opportunities else 0} for c, cnt in country_data]
        nature_list = [{'name': n, 'count': cnt, 'percentage': round(cnt/len(opportunities)*100, 1) if opportunities else 0} for n, cnt in nature_data]
        
        # --- توليد الرسم البياني لأكثر البلدان طلباً ---
        c_labels = [c['name'] for c in country_list[:7] if c['count'] > 0]
        c_sizes = [c['count'] for c in country_list[:7] if c['count'] > 0]
        c_pie = self._generate_pie_chart(c_labels, c_sizes, "Top Countries")

        # --- توليد الرسم البياني لطبيعة القطع ---
        n_labels = [n['name'] for n in nature_list[:6] if n['count'] > 0]
        n_sizes = [n['count'] for n in nature_list[:6] if n['count'] > 0]
        n_pie = self._generate_pie_chart(n_labels, n_sizes, "Part Natures")

        return {
            'total_opportunities': len(opportunities),
            'countries': country_list,
            'part_natures': nature_list,
            'countries_pie': c_pie, # إرسال رسم البلدان للواجهة
            'natures_pie': n_pie,   # إرسال رسم القطع للواجهة
        }

    def _get_opportunity_stages(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        stages = defaultdict(int)
        for opp in opportunities:
            stage_name = opp.stage_id.name if opp.stage_id else 'Unassigned'
            stages[stage_name] += 1
        
        stage_order = ['New Lead', 'Needs Identification', 'Vendor Sourcing', 'Proposal Sent', 'Waiting for Response', 'Won', 'Lost']
        stage_data = []
        for stage in stage_order:
            if stage in stages:
                stage_data.append({'name': stage, 'count': stages[stage]})
        for stage, count in sorted(stages.items(), key=lambda x: x[1], reverse=True):
            if stage not in stage_order:
                stage_data.append({'name': stage, 'count': count})

        chart_labels = [s['name'] for s in stage_data if s['count'] > 0]
        chart_sizes = [s['count'] for s in stage_data if s['count'] > 0]
        
        pie_chart_base64 = self._generate_pie_chart(chart_labels, chart_sizes, "Stages Breakdown")
        bar_chart_base64 = self._generate_bar_chart(chart_labels, chart_sizes, "Stage Comparison") # توليد الأعمدة

        return {
            'stages': stage_data,
            'pie_chart': pie_chart_base64,
            'bar_chart': bar_chart_base64 # إرسال الأعمدة للواجهة
        }
    def _get_waiting_for_response(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('stage_id.name', '=', 'Waiting for Response'),
            ('stage_id.name', 'not in', ['Won', 'Lost', 'WON', 'LOST']), 
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        salesperson_data = defaultdict(int)
        for opp in opportunities:
            user_name = opp.create_uid.name if opp.create_uid else 'Unassigned'
            salesperson_data[user_name] += 1
        
        sorted_data = sorted(salesperson_data.items(), key=lambda x: x[1], reverse=True)
        return {
            'total_waiting': len(opportunities),
            'by_salesperson': [{'name': s, 'count': c} for s, c in sorted_data]
        }

    def _get_lost_opportunities(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        lost_opps = OpportunityObj.with_context(active_test=False).search([
            ('type', '=', 'opportunity'),
            ('stage_id.name', 'in', ['Lost', 'LOST']), 
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())

        lost_reasons = defaultdict(int)
        lost_by_brand = defaultdict(lambda: defaultdict(int))

        for opp in lost_opps:
            reason = self._get_opportunity_lost_reason(opp)
            lost_reasons[reason] += 1
            brand = self._get_opportunity_brand(opp)
            lost_by_brand[reason][brand] += 1

        reason_data = sorted(lost_reasons.items(), key=lambda x: x[1], reverse=True)
        lost_reason_details = []
        for reason, count in reason_data:
            brands = [{'name': b, 'count': c} for b, c in sorted(lost_by_brand[reason].items(), key=lambda x: x[1], reverse=True)]
            lost_reason_details.append({
                'reason': reason,
                'count': count,
                'brands': brands
            })

        lost_labels = [r['reason'] for r in lost_reason_details if r['count'] > 0]
        lost_sizes = [r['count'] for r in lost_reason_details if r['count'] > 0]
        lost_pie = self._generate_pie_chart(lost_labels, lost_sizes, "Lost Reasons")

        return {
            'total_lost': len(lost_opps),
            'lost_reasons': lost_reason_details,
            'pie_chart': lost_pie,
        }

    def _get_sales_data(self, date_from, date_to, prev_from, prev_to):
        OpportunityObj = self.env['crm.lead']
        current_opps = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        prev_opps = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', prev_from),
            ('create_date', '<=', prev_to),
        ] + self._get_security_domain())
        
        def calc_expected(opps):
            total_revenue = sum(opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0 for opp in opps)
            total_cost = sum(opp.total_cost_aed or 0.0 for opp in opps)
            return total_revenue, total_cost
        
        curr_revenue, curr_cost = calc_expected(current_opps)
        prev_revenue, prev_cost = calc_expected(prev_opps)
        
        def calc_actuals(opps):
            won_opps = opps.filtered(lambda o: o.stage_id and o.stage_id.name in ['Won', 'WON', 'Closed Won'])
            total_sales = sum(opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0 for opp in won_opps)
            total_cost = sum(opp.total_cost_aed or 0.0 for opp in won_opps)
            profit = total_sales - total_cost
            return len(won_opps), total_sales, total_cost, profit

        curr_orders_count, curr_sales, curr_sales_cost, curr_sales_profit = calc_actuals(current_opps)
        prev_orders_count, prev_sales, prev_sales_cost, prev_sales_profit = calc_actuals(prev_opps)
        
        return {
            'current': {
                'opportunities': len(current_opps),
                'expected_revenue': curr_revenue,
                'expected_costs': curr_cost,
                'possible_profit': curr_revenue - curr_cost,
                'orders_count': curr_orders_count,
                'total_sales': curr_sales,
                'purchase_costs': curr_sales_cost,
                'actual_profit': curr_sales_profit,
            },
            'previous': {
                'opportunities': len(prev_opps),
                'expected_revenue': prev_revenue,
                'expected_costs': prev_cost,
                'possible_profit': prev_revenue - prev_cost,
                'orders_count': prev_orders_count,
                'total_sales': prev_sales,
                'purchase_costs': prev_sales_cost,
                'actual_profit': prev_sales_profit,
            },
            'conversion_inquiry_to_order': round((curr_orders_count / len(current_opps) * 100) if len(current_opps) > 0 else 0, 2),
            'conversion_revenue_to_sales': round((curr_sales / curr_revenue * 100) if curr_revenue > 0 else 0, 2),
            'conversion_profit_possible_to_actual': round((curr_sales_profit / (curr_revenue - curr_cost) * 100) if (curr_revenue - curr_cost) > 0 else 0, 2),
        }

    def _get_brand_performance(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())

        opp_by_brand = defaultdict(lambda: {'opp_count': 0, 'expected_rev': 0.0, 'expected_cost': 0.0, 'won_count': 0, 'actual_sales': 0.0})
        for opp in opportunities:
            brand = self._get_opportunity_brand(opp)
            opp_by_brand[brand]['opp_count'] += 1
            opp_by_brand[brand]['expected_rev'] += (opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0)
            opp_by_brand[brand]['expected_cost'] += (opp.total_cost_aed or 0.0)
            if opp.stage_id and opp.stage_id.name in ['Won', 'WON', 'Closed Won']:
                opp_by_brand[brand]['won_count'] += 1
                opp_by_brand[brand]['actual_sales'] += (opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0)

        brand_data = []
        sorted_brands = sorted(opp_by_brand.items(), key=lambda x: x[1]['actual_sales'], reverse=True)
        for idx, (brand, data) in enumerate(sorted_brands, start=1):
            conversion_inquiry = round((data['won_count'] / data['opp_count'] * 100) if data['opp_count'] > 0 else 0, 2)
            conversion_revenue = round((data['actual_sales'] / data['expected_rev'] * 100) if data['expected_rev'] > 0 else 0, 2)
            
            brand_data.append({
                'position': idx,
                'name': brand,
                'opportunities': data['opp_count'],
                'sale_orders': data['won_count'],
                'inquiry_to_sales_conversion': conversion_inquiry,
                'expected_revenue': data['expected_rev'],
                'expected_cost': data['expected_cost'],
                'sales_amount': data['actual_sales'],
                'expected_revenue_to_sales': conversion_revenue,
            })
            
        # --- الإضافة الجديدة: توليد الرسم البياني العمودي لأعلى 10 ماركات مبيعاً ---
        # نأخذ فقط الماركات التي لديها مبيعات فعلية لتجنب الأعمدة الفارغة
        top_sales_brands = [b for b in brand_data if b['sales_amount'] > 0][:10]
        bar_labels = [b['name'] for b in top_sales_brands]
        bar_sizes = [b['sales_amount'] for b in top_sales_brands]
        
        # استخدام الدالة الموجودة مسبقاً في ملفك لإنشاء أعمدة
        sales_bar_chart = self._generate_bar_chart(bar_labels, bar_sizes, "Actual Sales by Brand (Top 10)")

        return {
            'brands': brand_data[:20],
            'bar_chart': sales_bar_chart  # تمرير الرسم إلى ملف XML
        }
    # === دالة أداء المندوبين معدلة حسب طلبك باستخدام create_uid ===
    def _get_salesperson_performance(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())

        salesperson_data = defaultdict(lambda: {'opp_count': 0, 'expected_rev': 0.0, 'won_count': 0, 'actual_sales': 0.0})
        for opp in opportunities:
            user_name = opp.create_uid.name if opp.create_uid else 'Unassigned'
            salesperson_data[user_name]['opp_count'] += 1
            salesperson_data[user_name]['expected_rev'] += (opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0)
            if opp.stage_id and opp.stage_id.name in ['Won', 'WON', 'Closed Won']:
                salesperson_data[user_name]['won_count'] += 1
                salesperson_data[user_name]['actual_sales'] += (opp.expected_revenue_after_discount_aed or opp.total_price_aed or 0.0)

        performance = []
        for name, data in sorted(salesperson_data.items()):
            avg_order = round(data['actual_sales'] / data['won_count'], 2) if data['won_count'] > 0 else 0
            conversion_inquiry = round((data['won_count'] / data['opp_count'] * 100) if data['opp_count'] > 0 else 0, 2)
            conversion_revenue = round((data['actual_sales'] / data['expected_rev'] * 100) if data['expected_rev'] > 0 else 0, 2)
            
            performance.append({
                'name': name,
                'opportunities': data['opp_count'],
                'sale_orders': data['won_count'],
                'inquiry_to_sales_conversion': conversion_inquiry,
                'expected_revenue': data['expected_rev'],
                'sales_amount': data['actual_sales'],
                'average_order_value': avg_order,
                'expected_revenue_to_sales': conversion_revenue,
            })
            
        return {'salespersons': sorted(performance, key=lambda x: x['sales_amount'], reverse=True)}

    # === الدالة الجديدة لترتيب صناع جهات الاتصال ===
    def _get_contact_creation_ranking(self, date_from, date_to):
        PartnerObj = self.env['res.partner']
        
        domain = [
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ]
        
        is_manager = self.env.user.has_group('sales_team.group_sale_manager') or self.env.user.has_group('base.group_system')
        if not is_manager:
            domain.append(('create_uid', '=', self.env.uid))
            
        partners = PartnerObj.search(domain)
        
        sp_contacts = defaultdict(int)
        for p in partners:
            user_name = p.create_uid.name if p.create_uid else 'System/Website'
            sp_contacts[user_name] += 1
            
        ranking = []
        for idx, (name, count) in enumerate(sorted(sp_contacts.items(), key=lambda x: x[1], reverse=True), start=1):
            ranking.append({
                'position': idx,
                'name': name, 
                'count': count
            })
            
        return ranking

    # === الدالة الجديدة لأكثر 20 قطعة طلباً ===
    def _get_top_part_numbers(self, date_from, date_to):
        OpportunityObj = self.env['crm.lead']
        opportunities = OpportunityObj.search([
            ('type', '=', 'opportunity'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ] + self._get_security_domain())
        
        part_counts = defaultdict(int)
        
        # الاتصال بنموذج "احتياجات العميل"
        NeedLineObj = self.env.get('customer.need.line')
        
        if NeedLineObj is not None:
            # البحث التلقائي عن الحقل الذي يربط هذه السطور بالفرصة البيعية
            lead_link_field = False
            for fname, f in NeedLineObj._fields.items():
                if f.type == 'many2one' and f.comodel_name == 'crm.lead':
                    lead_link_field = fname
                    break
            
            if lead_link_field:
                # جلب جميع السطور التابعة للفرص المحددة في هذا الشهر
                lines = NeedLineObj.search([(lead_link_field, 'in', opportunities.ids)])
                for line in lines:
                    if hasattr(line, 'reference') and line.reference:
                        part_name = line.reference.name if hasattr(line.reference, 'name') else str(line.reference.display_name)
                        if part_name:
                            part_counts[part_name] += 1
            else:
                for opp in opportunities:
                    for fname, f in OpportunityObj._fields.items():
                        if f.type == 'one2many' and f.comodel_name == 'customer.need.line':
                            for line in opp[fname]:
                                if hasattr(line, 'reference') and line.reference:
                                    part_name = line.reference.name if hasattr(line.reference, 'name') else str(line.reference.display_name)
                                    if part_name:
                                        part_counts[part_name] += 1
                            break

        ranking = []
        # جلب أكثر 20 قطعة طلباً وترتيبها تنازلياً
        for idx, (part, count) in enumerate(sorted(part_counts.items(), key=lambda x: x[1], reverse=True)[:20], start=1):
            ranking.append({
                'position': idx,
                'part_number': part,
                'count': count
            })
            
        return ranking