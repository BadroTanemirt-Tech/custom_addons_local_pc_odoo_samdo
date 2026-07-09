from odoo import api, fields, models, _
import logging

_logger = logging.getLogger(__name__)

class CRMLeadMigration(models.Model):
    _inherit = 'crm.lead'

    def update_stage_entry_dates(self):
        opportunities = self.env['crm.lead'].search([
            ('type', '=', 'opportunity'),
            ('stage_entry_date', '=', False),
            ('create_date', '!=', False)
        ])
        
        for opp in opportunities:
            opp.write({
                'stage_entry_date': opp.create_date,
                'last_stage_id': opp.stage_id.id
            })
        
        _logger.info(f"Updated stage_entry_date for {len(opportunities)} opportunities")
        return True

    def check_and_mark_overdue_opportunities(self):
        from datetime import timedelta
        now = fields.Datetime.now()
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        excluded_stages = self.env['crm.stage'].search([('name', 'in', excluded_stage_names)])
        opportunities = self.env['crm.lead'].search([
            ('type', '=', 'opportunity'),
            ('stage_id', 'not in', excluded_stages.ids),
            ('stage_entry_date', '!=', False),
            ('is_overdue', '=', False)
        ])
        overdue_count = 0
        for opp in opportunities:
            stage_name = opp.stage_id.name if opp.stage_id else ''
            time_in_stage = now - opp.stage_entry_date
            is_opp_overdue = False            
            if stage_name == 'New Lead' and time_in_stage >= timedelta(days=1):
                is_opp_overdue = True
            elif stage_name == 'Needs Identification' and time_in_stage >= timedelta(days=2):
                is_opp_overdue = True
            elif stage_name == 'Vendor Sourcing' and time_in_stage >= timedelta(days=1):
                is_opp_overdue = True
            elif stage_name == 'Proposal Sent' and time_in_stage >= timedelta(days=1):
                is_opp_overdue = True
            elif stage_name == 'Waiting for Response':
                if not opp.call_1_done:
                    time_since_entry = now - opp.stage_entry_date
                    if time_since_entry >= timedelta(days=1):
                        is_opp_overdue = True
                elif opp.call_1_done and not opp.call_2_done:
                    if opp.call_1_pressed_date:
                        time_since_call_1 = now - opp.call_1_pressed_date
                        if time_since_call_1 >= timedelta(days=1):
                            is_opp_overdue = True
                elif opp.call_1_done and opp.call_2_done and not opp.call_3_done:
                    if opp.call_2_pressed_date:
                        time_since_call_2 = now - opp.call_2_pressed_date
                        if time_since_call_2 >= timedelta(days=2):
                            is_opp_overdue = True
                elif opp.call_1_done and opp.call_2_done and opp.call_3_done:
                    if opp.call_3_pressed_date:
                        time_since_call_3 = now - opp.call_3_pressed_date
                        if time_since_call_3 >= timedelta(days=3):
                            is_opp_overdue = True
            if is_opp_overdue:
                opp.write({'is_overdue': True})
                overdue_count += 1
        _logger.info(f"Marked {overdue_count} opportunities as overdue")
        return True

    def fix_null_constraints(self):
        """
        Safe migration script to fix NULL values in required fields.
        This ensures data integrity before applying NOT NULL constraints.
        """
        _logger.info("Starting migration to fix NULL constraints...")
        
        # 1. Fix contact_source NULL in res_partner
        # First, ensure we have at least one contact source
        contact_source_model = self.env['contact.source']
        default_source = contact_source_model.search([('active', '=', True)], limit=1)
        if not default_source:
            # Create a default source if none exists
            default_source = contact_source_model.create({
                'name': 'Unknown',
                'active': True
            })
            _logger.info(f"Created default contact source: {default_source.name}")
        
        # Update partners with NULL contact_source
        partners_no_source = self.env['res.partner'].search([
            ('contact_source', '=', False)
        ])
        if partners_no_source:
            partners_no_source.write({'contact_source': default_source.id})
            _logger.info(f"Updated {len(partners_no_source)} partners with NULL contact_source")
        
        # 2. Fix mobile NULL in res_partner
        # Use SQL directly to avoid constraint violations (mobile must be unique)
        cr = self.env.cr
        try:
            # Get partners with NULL mobile
            cr.execute("SELECT id FROM res_partner WHERE mobile IS NULL OR mobile = ''")
            partner_ids = [row[0] for row in cr.fetchall()]
            
            if partner_ids:
                # Get existing mobiles to avoid duplicates
                cr.execute("SELECT DISTINCT mobile FROM res_partner WHERE mobile IS NOT NULL AND mobile != ''")
                existing_mobiles = {row[0] for row in cr.fetchall()}
                
                fixed_count = 0
                import time
                base_timestamp = int(time.time())
                
                for partner_id in partner_ids:
                    # Generate unique mobile using timestamp + partner ID
                    unique_mobile = f"+PLACEHOLDER{base_timestamp}{partner_id}"
                    
                    # Ensure uniqueness
                    counter = 0
                    while unique_mobile in existing_mobiles:
                        unique_mobile = f"+PLACEHOLDER{base_timestamp}{partner_id}_{counter}"
                        counter += 1
                    
                    # Update directly via SQL to bypass constraints
                    cr.execute(
                        "UPDATE res_partner SET mobile = %s WHERE id = %s",
                        (unique_mobile, partner_id)
                    )
                    existing_mobiles.add(unique_mobile)
                    fixed_count += 1
                
                cr.commit()
                _logger.info(f"Updated {fixed_count} partners with NULL mobile (using unique placeholder values)")
            else:
                _logger.info("No partners with NULL mobile found")
        except Exception as e:
            cr.rollback()
            _logger.error(f"Error updating mobile fields: {str(e)}")
            raise
        
        # 3. Fix car_id NULL in customer_need_line
        # Try to find a valid car from the partner's cars
        need_lines_no_car = self.env['customer.need.line'].search([
            ('car_id', '=', False)
        ])
        if need_lines_no_car:
            fixed_count = 0
            for line in need_lines_no_car:
                if line.lead_id and line.lead_id.partner_id:
                    # Try to get the first car of the partner
                    partner_cars = self.env['customer.car'].search([
                        ('partner_id', '=', line.lead_id.partner_id.id)
                    ], limit=1)
                    if partner_cars:
                        line.write({'car_id': partner_cars[0].id})
                        fixed_count += 1
            
            if fixed_count > 0:
                _logger.info(f"Fixed {fixed_count} customer need lines by assigning partner's first car")
            
            # Log remaining lines that couldn't be fixed
            remaining = need_lines_no_car.filtered(lambda l: not l.car_id)
            if remaining:
                line_ids = remaining.ids
                _logger.warning(f"Found {len(remaining)} customer need lines with NULL car_id that couldn't be auto-fixed. IDs: {line_ids}")
                _logger.warning("These lines need manual review - either assign a car or delete them if invalid.")
        
        _logger.info("Migration to fix NULL constraints completed successfully")
        return True