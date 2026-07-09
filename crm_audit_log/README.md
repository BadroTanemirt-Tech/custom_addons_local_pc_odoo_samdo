# CRM Audit Log Module

## Description
This module provides comprehensive audit logging for all CRM operations. It tracks create, update, delete, and access operations on CRM leads and opportunities.

## Features
- **Create Tracking**: Logs who created which opportunity/lead and when
- **Update Tracking**: Tracks all field changes with old and new values
- **Delete Tracking**: Records who deleted which records
- **Access Tracking**: Optional tracking of who viewed records (disabled by default for performance)
- **Detailed Log View**: View all changes with field-level details
- **Search & Filter**: Advanced search and filtering capabilities
- **User Information**: Tracks user, IP address, and session information

## Installation
1. Copy the module to your `custom_addons` directory
2. Update the apps list in Odoo
3. Install the "CRM Audit Log" module

## Usage
1. Navigate to **CRM > Configuration > CRM Log**
2. View all audit logs with filters for:
   - Action type (Create, Update, Delete, View)
   - Date range (Today, This Week, This Month)
   - User
   - Record

## Menu Location
The CRM Log menu is located in:
**CRM > Configuration > CRM Log** (before Stage Management)

## Technical Details
- Model: `crm.audit.log`
- Tracks: `crm.lead` model operations
- Storage: All logs stored in database
- Performance: Optimized to minimize impact on CRM operations

