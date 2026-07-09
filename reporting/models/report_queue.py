from odoo import models, fields, api, _
from odoo.tools.sql import column_exists, create_column
import base64
import logging
from datetime import datetime, timedelta

_logger = logging.getLogger(__name__)

class ReportGenerationQueue(models.Model):
    _name = 'report.generation.queue'
    _description = 'Report Generation Queue'
    _order = 'create_date desc'

    res_model = fields.Char(string='Related Model', required=True)
    res_id = fields.Integer(string='Related ID', required=True)
    report_name = fields.Char(string='Report Name', required=True, help="Technical name or XML ID of the report")
    user_id = fields.Many2one('res.users', string='Requested By', default=lambda self: self.env.user, required=True)
    status = fields.Selection([
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    ], string='Status', default='pending', required=True)
    attachment_id = fields.Many2one('ir.attachment', string='Generated PDF')
    error_message = fields.Text(string='Error Message')
    file_name = fields.Char(string='File Name')
    source = fields.Selection([
        ('crm', 'CRM'),
        ('sale', 'Sale')
    ], string='Report Source', default='crm', required=True)

    # ✅ FIX: Add unique constraint to prevent duplicate pending/processing entries
    # This enforces database-level uniqueness for pending/processing tasks per record
    _sql_constraints = [
        ('unique_pending_queue_per_record',
         'UNIQUE (res_model, res_id, report_name) WHERE status IN (\'pending\', \'processing\')',
         'Only one pending or processing report generation task per record is allowed.')
    ]

    def _auto_init(self):
        super(ReportGenerationQueue, self)._auto_init()
        if not column_exists(self.env.cr, self._table, 'source'):
            create_column(self.env.cr, self._table, 'source', 'varchar')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if self.env.context.get('process_immediately'):
            records._process_pending_reports_immediately()
        return records

    def _process_pending_reports_immediately(self):
        pending_reports = self.search([
            ('id', 'in', self.ids),
            ('status', '=', 'pending')
        ], order='id asc')
        for task in pending_reports:
            task._process_single_task()

    def process_queue(self):
        """Method to be called by cron to process pending reports."""
        pending_reports = self.search([('status', '=', 'pending')], limit=10, order='id asc')
        for task in pending_reports:
            task._process_single_task()

    def _process_single_task(self):
        self.ensure_one()
        try:
            self.write({'status': 'processing'})
            self.env.cr.commit()
        except Exception as commit_err:
            _logger.error("Failed to commit status change to processing: %s", str(commit_err))
            return False

        try:
            with self.env.cr.savepoint():
                report_ref = self.report_name
                try:
                    report_ref = int(report_ref)
                except (ValueError, TypeError):
                    pass

                if isinstance(report_ref, int):
                    report = self.env['ir.actions.report'].sudo().browse(report_ref)
                elif '.' in report_ref:
                    report = self.env.ref(report_ref).sudo()
                else:
                    report = self.env['ir.actions.report'].sudo().search([('report_name', '=', report_ref)], limit=1)

                if not report or not report.exists():
                    raise ValueError(f"Report {self.report_name} not found.")

                record = self.env[self.res_model].sudo().browse(self.res_id)
                if not record.exists():
                    raise ValueError(f"Record {self.res_model}({self.res_id}) not found.")

                pdf_content, _ = report._render_qweb_pdf(report.id, [self.res_id])

                attachment = self.env['ir.attachment'].sudo().create({
                    'name': self.file_name or f"Report_{self.id}.pdf",
                    'type': 'binary',
                    'datas': base64.b64encode(pdf_content),
                    'res_model': self.res_model,
                    'res_id': self.res_id,
                    'mimetype': 'application/pdf',
                })

                self.write({
                    'status': 'completed',
                    'attachment_id': attachment.id
                })

                if hasattr(record, 'attachment_id'):
                    record.with_context(skip_proposal_versioning=True).write({'attachment_id': attachment.id})
                elif self.res_model == 'crm.lead' and hasattr(record, 'last_invoice_attachment_id'):
                    record.write({'last_invoice_attachment_id': attachment.id})

            self.env.cr.commit()
            self._notify_user()
            return True

        except Exception as e:
            _logger.error("Failed to generate report in queue: %s", str(e))
            try:
                with self.env.cr.savepoint():
                    self.write({
                        'status': 'failed',
                        'error_message': str(e)
                    })
                self.env.cr.commit()
                self._notify_user()
            except Exception as write_err:
                _logger.critical("Failed to write task failure state: %s", str(write_err))
            return False

    def _notify_user(self):
        """Send a bus notification to the user."""
        if not self.user_id:
            return

        if self.status == 'completed' and self.attachment_id:
            notification_type = 'report_generation_finished'
            payload = {
                'task_id': self.id,
                'attachment_id': self.attachment_id.id,
                'file_name': self.attachment_id.name,
                'download_url': f'/web/content/{self.attachment_id.id}?download=true',
                'view_url': f'/web/content/{self.attachment_id.id}'
            }
            self.env['bus.bus']._sendone(self.user_id.partner_id, notification_type, payload)
        elif self.status == 'failed':
            notification_type = 'report_generation_failed'
            payload = {
                'task_id': self.id,
                'error_message': self.error_message or _('Unknown error occurred.'),
                'file_name': self.file_name or _('Report'),
            }
            self.env['bus.bus']._sendone(self.user_id.partner_id, notification_type, payload)

    def _cleanup_stale_tasks(self, timeout_minutes=5):
        """
        ✅ NEW: Clean up stale queue tasks that haven't been processed.
        Should be called by a separate cron job.
        
        Args:
            timeout_minutes: Mark tasks as failed if pending/processing longer than this
        """
        cutoff_time = datetime.now() - timedelta(minutes=timeout_minutes)
        stale_tasks = self.search([
            ('status', 'in', ['pending', 'processing']),
            ('create_date', '<', cutoff_time.isoformat())
        ])
        
        for task in stale_tasks:
            _logger.warning(
                f"Marking stale queue task {task.id} as failed "
                f"(pending/processing for {timeout_minutes}+ minutes)"
            )
            try:
                with self.env.cr.savepoint():
                    task.write({
                        'status': 'failed',
                        'error_message': f'Timeout: queue task pending or processing for more than {timeout_minutes} minutes'
                    })
                self.env.cr.commit()
                task._notify_user()
            except Exception as e:
                _logger.error("Failed to cleanup stale task %s: %s", task.id, str(e))