# CRM Monthly PDF Report Module

## Overview
This module generates comprehensive monthly CRM & Sales PDF reports with detailed statistics including contact metrics, brand inquiries, opportunity analysis, and financial performance data.

## Features

### 1. **Contact Overall Statistics**
- Total contact count with breakdown by type (Personal, Garage, Shop, B2B, etc.)
- Lead source analysis (Google Ads, Shop Visit, Outbound Visit, etc.)
- Monthly contact creation trends

### 2. **Brand Inquiries Analysis**
- Opportunities grouped by vehicle brands (MG, GAC, JETOUR, JAC, etc.)
- Car models breakdown per brand
- Top brands ranking

### 3. **Overall Opportunity Metrics**
- Country source distribution (UAE, Saudi Arabia, Oman, etc.)
- Part nature classification (ORG, OEM, Aftermarket, Used Parts)
- Geographic insights

### 4. **Opportunity Pipeline**
- Stages distribution (New Lead, Vendor Sourcing, Proposal Sent, Waiting for Response, Won, Perdu)
- Opportunities awaiting response by salesperson
- Lost opportunity analysis with reasons

### 5. **Financial Performance**
- Expected revenue vs. actual sales comparison
- Month-over-month sales analysis
- Profit margin tracking
- Conversion rates:
  - Inquiry to Order conversion
  - Expected Revenue to Sales conversion
  - Possible Profit to Actual Profit conversion

### 6. **Brand Performance**
- Sales amount per brand
- Expected revenue vs. actual sales per brand
- Conversion metrics by brand
- Top and underperforming brands identification

### 7. **Salesperson Metrics**
- Orders count and total sales amount per salesperson
- Average order value
- Inquiry to sales conversion rate
- Expected revenue to actual sales conversion

## Installation

### Step 1: Place Module in Custom Addons
Copy the module to your custom_addons directory:
```bash
cp -r crm_monthly_pdf_report /path/to/odoo-18.0/custom_addons/
```

### Step 2: Install Module in Odoo
1. Navigate to **Apps** menu
2. Update App List (Menu → Custom Applications)
3. Search for "CRM Monthly PDF Report"
4. Click **Install**

### Step 3: Configure Module Settings (Optional)
No additional configuration required. The module will automatically:
- Query all CRM opportunities created in the current month
- Calculate financial metrics based on related sales orders
- Identify lost opportunities via the "Perdu" stage

## Usage

### Method 1: Menu Item
1. Go to **CRM** → **Monthly CRM Report**
2. A PDF will be automatically generated and downloaded

### Method 2: Direct Action
1. Open any CRM Lead/Opportunity view
2. Click the **"📊 Download Monthly Report"** button in the top menu
3. The PDF will be generated with current month data

### Method 3: Programmatic
```python
# In Python code or server action
report = self.env['ir.actions.report'].search([
    ('report_name', '=', 'crm_monthly_pdf_report.monthly_report_template')
], limit=1)

# Generate PDF for current month
report_action = report.report_action(self.env['crm.lead'])
```

## Custom Business Logic

### Lost Opportunities Identification
**IMPORTANT**: This module uses a **custom "Perdu" stage** to identify lost opportunities, NOT the standard Odoo `active=False` flag.

To mark an opportunity as lost:
1. Move the opportunity to the **"Perdu"** stage
2. Optionally set the `lost_reason` field (custom field, must be created if not exists)

### Data Filtering Rules
- **Opportunities**: `type='opportunity'` created in the current month
- **Lost Opportunities**: `stage_id.name='Perdu'`
- **Sales Orders**: Confirmed (`state in ['sale', 'done']`) in the current month
- **Contacts**: Type='lead' created in the current month

## Report Sections

### Page 1: Title Page
Company name and report month

### Page 2: Contact Overall
- Contact statistics by type
- Lead sources breakdown
- New contacts created this month

### Page 3: Overall Brand Inquiries
- Opportunities by brand
- Top car models per brand
- Brand-specific inquiry counts

### Page 4: Overall Opportunity
- Geographic distribution
- Part nature classification
- Market segment analysis

### Page 5: Opportunity Pipeline
- Stage distribution
- Opportunities waiting for response by salesperson
- Pipeline health metrics

### Page 6: Lost Reasons Analysis
- Reasons for lost opportunities
- Lost opportunities by brand
- Actionable insights

### Page 7: Sales Summary
- Opportunities vs. Orders conversion
- Financial metrics (Revenue, Costs, Profit)
- Month-over-month comparison
- Conversion rate KPIs

### Page 8: Expected Revenue & Costs
- Brand-wise revenue and cost projections
- Cost structure analysis

### Page 9: Sales by Brand
- Total sales amount per brand
- Top performing brands ranking

### Page 10: Brand Conversion Analysis
- Detailed conversion metrics per brand
- Expected vs. actual performance
- Underperforming brands identification

### Page 11-12: Salesperson Performance
- Individual salesperson metrics
- Order count and average order value
- Conversion rates per salesperson
- Performance ranking

### Page 13: Thank You
Report completion page with generation date

## Database Fields Required

The module requires the following fields to function properly:

### CRM Lead Model (`crm.lead`)
- `type`: 'opportunity' or 'lead'
- `stage_id`: Opportunity stage (must have "Perdu" stage)
- `vehicle_brand_id`: Related vehicle brand (custom field)
- `vehicle_model_id`: Related vehicle model (custom field)
- `source_id`: Lead source
- `expected_revenue`: Expected opportunity value
- `user_id`: Assigned salesperson
- `partner_id`: Related contact/partner
- `lost_reason`: Reason for lost opportunities (custom field)
- `part_nature`: Type of parts (custom field)

### Sale Order Model (`sale.order`)
- `date_order`: Order date
- `state`: Order state
- `amount_total`: Total order amount
- `user_id`: Responsible salesperson

### Partner Model (`res.partner`)
- `contact_type`: Type of contact (custom field)
- `country_id`: Country

## Custom Fields to Create (if not existing)

Add these custom fields to `crm.lead`:

```xml
<record id="field_crm_lead_vehicle_brand" model="ir.model.fields">
    <field name="name">vehicle_brand_id</field>
    <field name="model">crm.lead</field>
    <field name="type">many2one</field>
    <field name="relation">vehicle.brand</field>
    <field name="string">Vehicle Brand</field>
</record>

<record id="field_crm_lead_vehicle_model" model="ir.model.fields">
    <field name="name">vehicle_model_id</field>
    <field name="model">crm.lead</field>
    <field name="type">many2one</field>
    <field name="relation">vehicle.model</field>
    <field name="string">Vehicle Model</field>
</record>

<record id="field_crm_lead_lost_reason" model="ir.model.fields">
    <field name="name">lost_reason</field>
    <field name="model">crm.lead</field>
    <field name="type">selection</field>
    <field name="selection">
        [('enquiry_only', 'Enquiry Only'),
         ('customer_waited', 'Customer Waited'),
         ('cheaper_option', 'Cheaper Option'),
         ('too_expensive', 'Too Expensive'),
         ('not_stock', 'Not in Stock'),
         ('late_quote', 'Late Quotation'),
         ('not_responding', 'Not Responding'),
         ('no_price', 'No Price Provided'),
         ('part_unavailable', 'Part Unavailable')]
    </field>
    <field name="string">Lost Reason</field>
</record>

<record id="field_crm_lead_part_nature" model="ir.model.fields">
    <field name="name">part_nature</field>
    <field name="model">crm.lead</field>
    <field name="type">selection</field>
    <field name="selection">
        [('org', 'OEM'),
         ('aftermarket', 'Aftermarket'),
         ('used', 'Used Parts'),
         ('none', 'None')]
    </field>
    <field name="string">Part Nature</field>
</record>
```

## Customization Guide

### Changing Report Layout
Edit `reports/crm_monthly_report.xml` to modify:
- Colors and branding (adjust hex color codes like `#E74C3C`, `#003DA5`)
- Table formatting and spacing
- Page breaks and sections
- Font sizes and styles

### Adding New Metrics
Edit `models/monthly_report_template.py`:
1. Add new method `_get_custom_metric()` in `CRMMonthlyReportTemplate` class
2. Call method in `_get_report_values()` and add to `report_data` dict
3. Update QWeb template to display new data

### Changing Date Range
By default, the report generates for the current month. To customize:

Edit `_get_report_values()` in `monthly_report_template.py`:
```python
# Change from current month to custom range
date_from = fields.Date.from_string('2026-04-01')
date_to = fields.Date.from_string('2026-04-30')
```

## Troubleshooting

### Report Not Generating
1. Check module is installed: **Settings** → **Technical** → **Modules**
2. Verify CRM module is installed
3. Check database has CRM leads with opportunities

### Missing Data in Report
1. Verify custom fields exist (vehicle_brand_id, vehicle_model_id, etc.)
2. Ensure opportunities have proper stage assignment
3. Check that lost opportunities use "Perdu" stage (not archived)
4. Verify sales orders are confirmed (state='sale' or 'done')

### Styling Issues
1. Check PDF viewer supports inline CSS
2. Try exporting from different browser
3. Verify color values are valid hex codes

## Security & Permissions

The report respects standard Odoo security:
- Users must have **CRM** module access (`crm.group_use_lead`)
- Users can only see data they have access to
- Report data is filtered by user's assigned records

## Performance Considerations

For large databases with many opportunities:
1. Report generation may take 10-30 seconds for 1000+ opportunities
2. Consider running reports during off-peak hours
3. The module uses efficient SQL queries and grouping

## Support & Issues

For bugs or feature requests, please:
1. Check if custom fields are properly created
2. Verify all required stages exist (especially "Perdu")
3. Ensure data integrity in CRM module
4. Check Odoo logs for any errors

## Module Dependencies

Required:
- `crm`: Odoo CRM module
- `sale`: Odoo Sales module
- `web`: Odoo Web interface

## License

This module is licensed under LGPL-3. See LICENSE file for details.

## Author

Created for Odoo 18 CRM reporting automation
