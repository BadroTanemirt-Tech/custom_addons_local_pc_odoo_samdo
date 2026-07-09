from odoo import models
import re
import logging

_logger = logging.getLogger(__name__)

class MailMail(models.Model):
    _inherit = "mail.mail"

    def _is_blocked_email(self, email):
        """Check for placeholder emails."""
        if not email:
            return False
        email = email.lower()
        return bool(re.match(r'^client\d+@samdo\.ae$', email))

    def _send(self, **kwargs):
        for mail in self:
            if not mail.email_to:
                continue

            # Parse all recipients
            recipients = []
            for e in mail.email_to.replace(';', ',').split(','):
                e = e.strip()
                if not e:
                    continue
                # Handle Name <email> format
                if '<' in e and '>' in e:
                    e_addr = e.split('<')[1].split('>')[0].strip()
                else:
                    e_addr = e
                if self._is_blocked_email(e_addr):
                    _logger.warning(
                        "Blocked placeholder email at SMTP layer: %s (mail_id=%s)",
                        e_addr,
                        mail.id
                    )
                else:
                    recipients.append(e)

            if not recipients:
                mail.write({
                    'state': 'cancel',
                    'failure_reason': 'All recipients blocked at SMTP layer'
                })
                continue

            mail.email_to = ','.join(recipients)

        # Call original send with remaining recipients
        return super(MailMail, self)._send(**kwargs)