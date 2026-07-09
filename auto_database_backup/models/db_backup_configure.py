import boto3
import dropbox
import errno
import ftplib
import json
import logging
import os
import paramiko
import random
import requests
import shutil
import subprocess
import tempfile
import time
import warnings
import odoo
from datetime import timedelta
from nextcloud import NextCloud
from requests.auth import HTTPBasicAuth
from werkzeug import urls
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import find_pg_tool, exec_pg_environ
from odoo.http import request
from odoo.service import db

import nextcloud_client

_logger = logging.getLogger(__name__)
ONEDRIVE_SCOPE = ['offline_access openid Files.ReadWrite.All']
MICROSOFT_GRAPH_END_POINT = "https://graph.microsoft.com"
GOOGLE_AUTH_ENDPOINT = 'https://accounts.google.com/o/oauth2/auth'
GOOGLE_TOKEN_ENDPOINT = 'https://accounts.google.com/o/oauth2/token'
GOOGLE_API_BASE_URL = 'https://www.googleapis.com'  


class DbBackupConfigure(models.Model):
    """DbBackupConfigure class provides an interface to manage database
       backups of Local Server, Remote Server, Google Drive, Dropbox, Onedrive,
       Nextcloud and Amazon S3"""
    _name = 'db.backup.configure'
    _description = 'Automatic Database Backup'

    name = fields.Char(string='Name', required=True, help='Add the name')
    db_name = fields.Char(string='Database Name', required=True,
                          help='Name of the database')
    master_pwd = fields.Char(string='Master Password', required=True,
                             help='Master password')
    backup_format = fields.Selection([
        ('zip', 'Zip'),
        ('dump', 'Dump')
    ], string='Backup Format', default='zip', required=True,
        help='Format of the backup')
    backup_destination = fields.Selection([
        ('local', 'Local Storage'),
        ('google_drive', 'Google Drive'),
        ('ftp', 'FTP'),
        ('sftp', 'SFTP'),
        ('dropbox', 'Dropbox'),
        ('onedrive', 'Onedrive'),
        ('next_cloud', 'Next Cloud'),
        ('amazon_s3', 'Amazon S3')
    ], string='Backup Destination', help='Destination of the backup')
    backup_frequency = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
    ], default='daily', string='Backup Frequency', help='Frequency of Backup Scheduling')
    backup_path = fields.Char(string='Backup Path',
                              help='Local storage directory path')
    sftp_host = fields.Char(string='SFTP Host', help='SFTP host details')
    sftp_port = fields.Char(string='SFTP Port', default=22,
                            help='SFTP port details')
    sftp_user = fields.Char(string='SFTP User', copy=False,
                            help='SFTP user details')
    sftp_password = fields.Char(string='SFTP Password', copy=False,
                                help='SFTP password')
    sftp_path = fields.Char(string='SFTP Path', help='SFTP path details')
    ftp_host = fields.Char(string='FTP Host', help='FTP host details')
    ftp_port = fields.Char(string='FTP Port', default=21,
                           help='FTP port details')
    ftp_user = fields.Char(string='FTP User', copy=False,
                           help='FTP user details')
    ftp_password = fields.Char(string='FTP Password', copy=False,
                               help='FTP password')
    ftp_path = fields.Char(string='FTP Path', help='FTP path details')
    dropbox_client_key = fields.Char(string='Dropbox Client ID', copy=False,
                                     help='Client id of the dropbox')
    dropbox_client_secret = fields.Char(string='Dropbox Client Secret',
                                        copy=False,
                                        help='Client secret id of the dropbox')
    dropbox_refresh_token = fields.Char(string='Dropbox Refresh Token',
                                        copy=False,
                                        help='Refresh token for the dropbox')
    is_dropbox_token_generated = fields.Boolean(
        string='Dropbox Token Generated',
        compute='_compute_is_dropbox_token_generated',
        copy=False, help='Is the dropbox token generated or not?')
    dropbox_folder = fields.Char(string='Dropbox Folder',
                                 help='Dropbox folder')
    active = fields.Boolean(default=False, string='Active',
                            help='Activate the Scheduled Action or not')
    hide_active = fields.Boolean(string="Hide Active",
                                 help="Make active field to readonly")
    auto_remove = fields.Boolean(string='Remove Old Backups',
                                 help='Remove old backups')
    days_to_remove = fields.Integer(string='Remove After',
                                    help='Automatically delete stored backups'
                                         ' after this specified number of days')
    google_drive_folder_key = fields.Char(string='Drive Folder ID',
                                          help='Folder id of the drive')
    notify_user = fields.Boolean(string='Notify User',
                                 help='Send an email notification to user when'
                                      'the backup operation is successful'
                                      'or failed')
    user_id = fields.Many2one('res.users', string='User',
                              help='Name of the user')
    backup_filename = fields.Char(string='Backup Filename',
                                  help='For Storing generated backup filename')
    generated_exception = fields.Char(string='Exception',
                                      help='Exception Encountered while Backup'
                                           'generation')
    onedrive_client_key = fields.Char(string='Onedrive Client ID', copy=False,
                                      help='Client ID of the onedrive')
    onedrive_client_secret = fields.Char(string='Onedrive Client Secret',
                                         copy=False, help='Client secret id of'
                                                          ' the onedrive')
    onedrive_access_token = fields.Char(string='Onedrive Access Token',
                                        copy=False,
                                        help='Access token for one drive')
    onedrive_refresh_token = fields.Char(string='Onedrive Refresh Token',
                                         copy=False,
                                         help='Refresh token for one drive')
    onedrive_token_validity = fields.Datetime(string='Onedrive Token Validity',
                                              copy=False,
                                              help='Token validity date')
    onedrive_folder_key = fields.Char(string='Folder ID',
                                      help='Folder id of the onedrive')
    is_onedrive_token_generated = fields.Boolean(
        string='onedrive Tokens Generated',
        compute='_compute_is_onedrive_token_generated',
        copy=False, help='Whether to generate onedrive token?')
    gdrive_refresh_token = fields.Char(string='Google drive Refresh Token',
                                       copy=False,
                                       help='Refresh token for google drive')
    gdrive_access_token = fields.Char(string='Google Drive Access Token',
                                      copy=False,
                                      help='Access token for google drive')
    is_google_drive_token_generated = fields.Boolean(
        string='Google drive Token Generated',
        compute='_compute_is_google_drive_token_generated', copy=False,
        help='Google drive token generated or not')
    gdrive_client_key = fields.Char(string='Google Drive Client ID',
                                    copy=False,
                                    help='Client id of the google drive')
    gdrive_client_secret = fields.Char(string='Google Drive Client Secret',
                                       copy=False,
                                       help='Client secret id of the google'
                                            ' drive')
    gdrive_token_validity = fields.Datetime(
        string='Google Drive Token Validity', copy=False,
        help='Token validity of the google drive')
    onedrive_redirect_uri = fields.Char(string='Onedrive Redirect URI',
                                        compute='_compute_redirect_uri',
                                        help='Redirect URI of the onedrive')
    gdrive_redirect_uri = fields.Char(string='Google Drive Redirect URI',
                                      compute='_compute_redirect_uri',
                                      help='Redirect URI of the google drive')
    domain = fields.Char(string='Domain Name', help="Field used to store the "
                                                    "name of a domain")
    next_cloud_user_name = fields.Char(string='User Name',
                                       help="Field used to store the user name"
                                            " for a Nextcloud account.")
    next_cloud_password = fields.Char(string='Password',
                                      help="Field used to store the password"
                                           " for a Nextcloud account.")
    nextcloud_folder_key = fields.Char(string='Next Cloud Folder Id',
                                       help="Field used to store the unique "
                                            "identifier for a Nextcloud "
                                            "folder.")
    aws_access_key = fields.Char(string="Amazon S3 Access Key",
                                 help="Field used to store the Access Key"
                                      " for an Amazon S3 bucket.")
    aws_secret_access_key = fields.Char(string='Amazon S3 Secret Key',
                                        help="Field used to store the Secret"
                                             " Key for an Amazon S3 bucket.")
    bucket_file_name = fields.Char(string='Bucket Name',
                                   help="Field used to store the name of an"
                                        " Amazon S3 bucket.")
    aws_folder_name = fields.Char(string='File Name',
                                  help="field used to store the name of a"
                                       " folder in an Amazon S3 bucket.")

    def action_s3cloud(self):
        """If it has aws_secret_access_key, which will perform s3cloud
         operations for connection test"""
        if self.aws_access_key and self.aws_secret_access_key:
            try:
                s3_client = boto3.client(
                    's3',
                    aws_access_key_id=self.aws_access_key,
                    aws_secret_access_key=self.aws_secret_access_key
                )
                response = s3_client.head_bucket(Bucket=self.bucket_file_name)
                if response['ResponseMetadata']['HTTPStatusCode'] == 200:
                    self.active = self.hide_active = True
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'type': 'success',
                            'title': _("Connection Test Succeeded!"),
                            'message': _(
                                "Everything seems properly set up!"),
                            'sticky': False,
                        }
                    }
                raise UserError(
                    _("Bucket not found. Please check the bucket name and"
                      " try again."))
            except Exception:
                self.active = self.hide_active = False
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'type': 'danger',
                        'title': _("Connection Test Failed!"),
                        'message': _("An error occurred while testing the "
                                     "connection."),
                        'sticky': False,
                    }
                }

    def action_nextcloud(self):
        """If it has next_cloud_password, domain, and next_cloud_user_name
         which will perform an action for nextcloud connection test"""
        if self.domain and self.next_cloud_password and \
                self.next_cloud_user_name:
            try:
                ncx = NextCloud(self.domain,
                                auth=HTTPBasicAuth(self.next_cloud_user_name,
                                                   self.next_cloud_password))
                data = ncx.list_folders('/').__dict__
                if data['raw'].status_code == 207:
                    self.active = self.hide_active = True
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'type': 'success',
                            'title': _("Connection Test Succeeded!"),
                            'message': _("Everything seems properly set up!"),
                            'sticky': False,
                        }
                    }
                else:
                    self.active = self.hide_active = False
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'type': 'danger',
                            'title': _("Connection Test Failed!"),
                            'message': _("An error occurred while testing the "
                                         "connection."),
                            'sticky': False,
                        }
                    }
            except Exception:
                self.active = self.hide_active = False
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'type': 'danger',
                        'title': _("Connection Test Failed!"),
                        'message': _("An error occurred while testing the "
                                     "connection."),
                        'sticky': False,
                    }
                }

    @api.depends('onedrive_redirect_uri', 'gdrive_redirect_uri')
    def _compute_redirect_uri(self):
        """Compute the redirect URI for onedrive and Google Drive"""
        for rec in self:
            rec.onedrive_redirect_uri = self.get_base_url() + '/onedrive/authentication'
            rec.gdrive_redirect_uri = self.get_base_url() + '/google_drive/authentication'

    @api.depends('onedrive_access_token', 'onedrive_refresh_token')
    def _compute_is_onedrive_token_generated(self):
        """Set true if onedrive tokens are generated"""
        for rec in self:
            rec.is_onedrive_token_generated = bool(
                rec.onedrive_access_token) and bool(rec.onedrive_refresh_token)

    @api.depends('dropbox_refresh_token')
    def _compute_is_dropbox_token_generated(self):
        """Set True if the dropbox refresh token is generated"""
        for rec in self:
            rec.is_dropbox_token_generated = bool(rec.dropbox_refresh_token)

    @api.depends('gdrive_access_token', 'gdrive_refresh_token')
    def _compute_is_google_drive_token_generated(self):
        """Set True if the Google Drive refresh token is generated"""
        for rec in self:
            rec.is_google_drive_token_generated = bool(
                rec.gdrive_access_token) and bool(rec.gdrive_refresh_token)

    def action_get_dropbox_auth_code(self):
        """Open a wizards to set up dropbox Authorization code"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Dropbox Authorization Wizard',
            'res_model': 'dropbox.auth.code',
            'view_mode': 'form',
            'target': 'new',
            'context': {'dropbox_auth': True}
        }

    def action_get_onedrive_auth_code(self):
        """Generate OneDrive authorization code."""
        AUTHORITY = 'https://login.microsoftonline.com/common/oauth2/v2.0/authorize'
        base_url = self.get_base_url()
        action_id = self.env["ir.actions.act_window"].sudo()._for_xml_id(
            "auto_database_backup.db_backup_configure_action")['id']
        url_return = f"{base_url}/web#id={self.id}&action={action_id}&view_type=form&model=db.backup.configure"
        state = {
            'backup_config_id': self.id,
            'url_return': url_return }
        params = {
            'response_type': 'code',
            'client_id': self.onedrive_client_key,
            'state': json.dumps(state),
            'scope': ONEDRIVE_SCOPE,
            'redirect_uri': f"{base_url}/onedrive/authentication",
            'prompt': 'consent',
            'access_type': 'offline'
        }
        return {
            'type': 'ir.actions.act_url',
            'target': 'self',
            'url': f"{AUTHORITY}?{urls.url_encode(params)}",
        }

    def action_get_gdrive_auth_code(self):
        """Generate Google Drive authorization code."""
        GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/auth"
        base_url = self.get_base_url()
        action_id = self.env["ir.actions.act_window"].sudo()._for_xml_id(
            "auto_database_backup.db_backup_configure_action")['id']
        url_return = f"{base_url}/web#id={self.id}&action={action_id}&view_type=form&model=db.backup.configure"
        state = {
            'backup_config_id': self.id,
            'url_return': url_return }
        params = {
            'response_type': 'code',
            'client_id': self.gdrive_client_key,
            'scope': 'https://www.googleapis.com/auth/drive https://www.googleapis.com/auth/drive.file',
            'redirect_uri': f"{base_url}/google_drive/authentication",
            'access_type': 'offline',
            'state': json.dumps(state),
            'approval_prompt': 'force',
        }
        auth_url = f"{GOOGLE_AUTH_ENDPOINT}?{urls.url_encode(params)}"
        return {
            'type': 'ir.actions.act_url',
            'target': 'self',
            'url': auth_url,
        }

    def generate_onedrive_refresh_token(self):
        """Generate OneDrive access token from refresh token if expired."""
        base_url = self.get_base_url()
        token_url = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
        headers = {"Content-type": "application/x-www-form-urlencoded"}
        data = {
            'client_id': self.onedrive_client_key,
            'client_secret': self.onedrive_client_secret,
            'scope': ONEDRIVE_SCOPE,
            'grant_type': "refresh_token",
            'redirect_uri': f"{base_url}/onedrive/authentication",
            'refresh_token': self.onedrive_refresh_token,
        }
        try:
            res = requests.post(token_url, data=data, headers=headers)
            res.raise_for_status()
            response = res.json() if res.ok else {}
            if response:
                expires_in = response.get('expires_in', 0)
                self.write({
                    'onedrive_access_token': response.get('access_token'),
                    'onedrive_refresh_token': response.get('refresh_token'),
                    'onedrive_token_validity': fields.Datetime.now() + timedelta(seconds=expires_in),
                })
        except requests.HTTPError as error:
            _logger.exception("Bad Microsoft OneDrive request: %s", error.response.content)
            raise error

    def get_onedrive_tokens(self, authorize_code):
        """Generate OneDrive tokens from authorization code."""
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        base_url = self.get_base_url()
        data = {
            'code': authorize_code,
            'client_id': self.onedrive_client_key,
            'client_secret': self.onedrive_client_secret,
            'grant_type': 'authorization_code',
            'scope': ONEDRIVE_SCOPE,
            'redirect_uri': f"{base_url}/onedrive/authentication",
        }
        token_url = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
        try:
            res = requests.post(token_url, data=data, headers=headers)
            res.raise_for_status()
            response = res.json() if res.ok else {}
            if response:
                expires_in = response.get('expires_in', 0)
                self.write({
                    'onedrive_access_token': response.get('access_token'),
                    'onedrive_refresh_token': response.get('refresh_token'),
                    'onedrive_token_validity': fields.Datetime.now() + timedelta(seconds=expires_in),
                })
        except requests.HTTPError as error:
            _logger.exception("Bad Microsoft OneDrive request: %s", error.response.content)
            raise error

    def generate_gdrive_refresh_token(self):
        """Generate Google Drive access token from refresh token if expired."""
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        data = {
            'refresh_token': self.gdrive_refresh_token,
            'client_id': self.gdrive_client_key,
            'client_secret': self.gdrive_client_secret,
            'grant_type': 'refresh_token',
        }
        try:
            res = requests.post(GOOGLE_TOKEN_ENDPOINT, data=data, headers=headers)
            res.raise_for_status()
            response = res.json() if res.ok else {}
            if response:
                expires_in = response.get('expires_in', 0)
                self.write({
                    'gdrive_access_token': response.get('access_token'),
                    'gdrive_token_validity': fields.Datetime.now() + timedelta(seconds=expires_in),
                })
        except requests.HTTPError as error:
            error_key = error.response.json().get("error", "unknown error")
            error_msg = _(
                "An error occurred while generating the token. Your "
                "authorization code may be invalid or has already expired [%s]. "
                "Please check your Client ID and secret on the Google APIs "
                "platform or try stopping and restarting your calendar "
                "synchronization.",
                error_key
            )
            raise UserError(error_msg)

    def get_gdrive_tokens(self, authorize_code):
        """Generate Google Drive tokens from authorization code."""
        base_url = request.env['ir.config_parameter'].get_param('web.base.url')
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        data = {
            'code': authorize_code,
            'client_id': self.gdrive_client_key,
            'client_secret': self.gdrive_client_secret,
            'grant_type': 'authorization_code',
            'redirect_uri': f"{base_url}/google_drive/authentication",
        }
        try:
            res = requests.post(GOOGLE_TOKEN_ENDPOINT, data=data, headers=headers)
            res.raise_for_status()
            response = res.json() if res.ok else {}
            if response:
                expires_in = response.get('expires_in', 0)
                self.write({
                    'gdrive_access_token': response.get('access_token'),
                    'gdrive_refresh_token': response.get('refresh_token'),
                    'gdrive_token_validity': fields.Datetime.now() + timedelta(
                        seconds=expires_in) if expires_in else False,
                })
        except requests.HTTPError:
            error_msg = _(
                "Something went wrong during your token generation. "
                "Your authorization code may be invalid."
            )
            raise UserError(error_msg)

    def get_dropbox_auth_url(self):
        """Return dropbox authorization url"""
        dbx_auth = dropbox.oauth.DropboxOAuth2FlowNoRedirect(
            self.dropbox_client_key,
            self.dropbox_client_secret,
            token_access_type='offline')
        return dbx_auth.start()

    def set_dropbox_refresh_token(self, auth_code):
        """Generate and set the dropbox refresh token from authorization code"""
        dbx_auth = dropbox.oauth.DropboxOAuth2FlowNoRedirect(
            self.dropbox_client_key,
            self.dropbox_client_secret,
            token_access_type='offline')
        outh_result = dbx_auth.finish(auth_code)
        self.dropbox_refresh_token = outh_result.refresh_token

    @api.constrains('db_name')
    def _check_db_credentials(self):
        """Validate entered database name and master password"""
        database_list = db.list_dbs(force=True)
        if self.db_name not in database_list:
            raise ValidationError(_("Invalid Database Name!"))
        try:
            odoo.service.db.check_super(self.master_pwd)
        except Exception:
            raise ValidationError(_("Invalid Master Password!"))

    def action_sftp_connection(self):
        """Test the sftp and ftp connection using entered credentials"""
        if self.backup_destination == 'sftp':
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            try:
                client.connect(hostname=self.sftp_host,
                               username=self.sftp_user,
                               password=self.sftp_password,
                               port=self.sftp_port)
                sftp = client.open_sftp()
                sftp.close()
            except Exception as e:
                raise UserError(_("SFTP Exception: %s", e))
            finally:
                client.close()
        elif self.backup_destination == 'ftp':
            try:
                ftp_server = ftplib.FTP()
                ftp_server.connect(self.ftp_host, int(self.ftp_port))
                ftp_server.login(self.ftp_user, self.ftp_password)
                ftp_server.quit()
            except Exception as e:
                raise UserError(_("FTP Exception: %s", e))
        self.active = self.hide_active = True
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Connection Test Succeeded!"),
                'message': _("Everything seems properly set up!"),
                'sticky': False,
            }
        }

    @api.onchange('backup_destination')
    def _onchange_back_up_local(self):
        """
        On change handler for the 'backup_destination' field. This method is
        triggered when the value of 'backup_destination' is changed. If the
        chosen backup destination is 'local', it sets the 'hide_active' field
        to True which make active field to readonly to False.
         """
        if self.backup_destination == 'local':
            self.hide_active = True

    def _schedule_auto_backup(self, frequency):
        """Function for generating and storing backup.
           Database backup for all the active records in backup configuration
           model will be created."""
        records = self.search([('backup_frequency', '=', frequency)])
        mail_template_success = self.env.ref(
            'auto_database_backup.mail_template_data_db_backup_successful')
        mail_template_failed = self.env.ref(
            'auto_database_backup.mail_template_data_db_backup_failed')
        for rec in records:
            backup_time = fields.datetime.utcnow().strftime("%Y-%m-%d_%H-%M-%S")
            backup_date_str = fields.Date.today().strftime('%d_%m_%Y')
            # File names requested by user:
            # - dump format: dump_29_03_2026.sql
            # - zip  format: dump_29_03_2026.zip (archive; contains dated dump_*.sql)
            if rec.backup_format == 'dump':
                backup_filename = f"dump_{backup_date_str}.sql"
            elif rec.backup_format == 'zip':
                backup_filename = f"dump_{backup_date_str}.zip"
            else:
                backup_filename = f"{rec.db_name}_{backup_time}.{rec.backup_format}"
            rec.backup_filename = backup_filename
            # Local backup
            if rec.backup_destination == 'local':
                try:
                    if not os.path.isdir(rec.backup_path):
                        os.makedirs(rec.backup_path)
                    backup_file = os.path.join(rec.backup_path,
                                               backup_filename)
                    f = open(backup_file, "wb")
                    self.dump_data(rec.db_name, f, rec.backup_format, rec.backup_frequency)
                    f.close()
                    # Remove older backups
                    if rec.auto_remove:
                        for filename in os.listdir(rec.backup_path):
                            file = os.path.join(rec.backup_path, filename)
                            create_time = fields.datetime.fromtimestamp(
                                os.path.getctime(file))
                            backup_duration = fields.datetime.utcnow() - create_time
                            if backup_duration.days >= rec.days_to_remove:
                                os.remove(file)
                    if rec.notify_user:
                        mail_template_success.send_mail(rec.id, force_send=True)
                except Exception as e:
                    rec.generated_exception = e
                    _logger.info('FTP Exception: %s', e)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
            # FTP backup
            elif rec.backup_destination == 'ftp':
                try:
                    ftp_server = ftplib.FTP()
                    ftp_server.connect(rec.ftp_host, int(rec.ftp_port), timeout=300)  # 5 minutes connection timeout
                    ftp_server.login(rec.ftp_user, rec.ftp_password)
                    ftp_server.encoding = "utf-8"
                    # Set socket timeout for data transfers
                    ftp_server.sock.settimeout(600)  # 10 minutes for data transfer
                    temp = tempfile.NamedTemporaryFile(
                        suffix='.%s' % rec.backup_format, delete=False)
                    try:
                        with open(temp.name, "wb+") as tmp:
                            self.dump_data(rec.db_name, tmp,
                                                    rec.backup_format, rec.backup_frequency)
                        
                        file_size = os.path.getsize(temp.name)
                        file_size_mb = file_size / (1024 * 1024)
                        _logger.info('Uploading file to FTP: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                        
                        try:
                            ftp_server.cwd(rec.ftp_path)
                        except ftplib.error_perm:
                            ftp_server.mkd(rec.ftp_path)
                            ftp_server.cwd(rec.ftp_path)
                        
                        # Use chunked upload with callback for progress tracking
                        chunk_size = 4 * 1024 * 1024  # 4MB chunks for maximum speed
                        uploaded_bytes = 0
                        start_time = time.time()
                        
                        def callback(chunk):
                            nonlocal uploaded_bytes
                            uploaded_bytes += len(chunk)
                            # Log progress every 50MB
                            if uploaded_bytes % (50 * 1024 * 1024) < chunk_size or uploaded_bytes >= file_size:
                                elapsed_time = time.time() - start_time
                                progress_pct = (uploaded_bytes / file_size) * 100
                                if uploaded_bytes > 0 and elapsed_time > 0:
                                    upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time
                                    remaining_bytes = file_size - uploaded_bytes
                                    estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                    _logger.info('FTP upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                                uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                progress_pct, upload_speed, estimated_remaining / 60)
                        
                        with open(temp.name, "rb") as f:
                            ftp_server.storbinary('STOR %s' % backup_filename, f, callback=callback, blocksize=chunk_size)
                        
                        elapsed_time = time.time() - start_time
                        upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                        _logger.info('FTP upload completed in %.1f seconds (Speed: %.2f MB/s)', elapsed_time, upload_speed)
                        
                        if rec.auto_remove:
                            files = ftp_server.nlst()
                            for file in files:
                                create_time = fields.datetime.strptime(
                                    ftp_server.sendcmd('MDTM ' + file)[4:],
                                    "%Y%m%d%H%M%S")
                                diff_days = (
                                        fields.datetime.now() - create_time).days
                                if diff_days >= rec.days_to_remove:
                                    ftp_server.delete(file)
                        ftp_server.quit()
                        if rec.notify_user:
                            mail_template_success.send_mail(rec.id,
                                                            force_send=True)
                    finally:
                        # Clean up temporary file
                        try:
                            if os.path.exists(temp.name):
                                os.unlink(temp.name)
                        except:
                            pass
                except Exception as e:
                    rec.generated_exception = e
                    _logger.error('FTP Exception: %s', e, exc_info=True)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
            # SFTP backup
            elif rec.backup_destination == 'sftp':
                client = paramiko.SSHClient()
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                temp = None
                try:
                    # Set longer timeout for connection
                    client.connect(
                        hostname=rec.sftp_host,
                        username=rec.sftp_user,
                        password=rec.sftp_password,
                        port=rec.sftp_port,
                        timeout=300  # 5 minutes connection timeout
                    )
                    sftp = client.open_sftp()
                    # Set socket timeout for data transfers
                    sftp.get_channel().settimeout(600)  # 10 minutes for data transfer
                    
                    temp = tempfile.NamedTemporaryFile(
                        suffix='.%s' % rec.backup_format, delete=False)
                    with open(temp.name, "wb+") as tmp:
                        self.dump_data(rec.db_name, tmp, rec.backup_format, rec.backup_frequency)
                    
                    file_size = os.path.getsize(temp.name)
                    file_size_mb = file_size / (1024 * 1024)
                    _logger.info('Uploading file to SFTP: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                    
                    try:
                        sftp.chdir(rec.sftp_path)
                    except IOError as e:
                        if e.errno == errno.ENOENT:
                            sftp.mkdir(rec.sftp_path)
                            sftp.chdir(rec.sftp_path)
                    
                    # Use chunked upload with callback for progress tracking
                    chunk_size = 4 * 1024 * 1024  # 4MB chunks for maximum speed
                    uploaded_bytes = 0
                    start_time = time.time()
                    
                    def callback(transferred, total):
                        nonlocal uploaded_bytes
                        uploaded_bytes = transferred
                        # Log progress every 50MB
                        if uploaded_bytes % (50 * 1024 * 1024) < chunk_size or uploaded_bytes >= file_size:
                            elapsed_time = time.time() - start_time
                            progress_pct = (uploaded_bytes / file_size) * 100
                            if uploaded_bytes > 0 and elapsed_time > 0:
                                upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time
                                remaining_bytes = file_size - uploaded_bytes
                                estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                _logger.info('SFTP upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                            uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                            progress_pct, upload_speed, estimated_remaining / 60)
                    
                    sftp.put(temp.name, backup_filename, callback=callback)
                    
                    elapsed_time = time.time() - start_time
                    upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                    _logger.info('SFTP upload completed in %.1f seconds (Speed: %.2f MB/s)', elapsed_time, upload_speed)
                    if rec.auto_remove:
                        files = sftp.listdir()
                        expired = list(filter(
                            lambda fl: (fields.datetime.now()
                                        - fields.datetime.fromtimestamp(
                                        sftp.stat(fl).st_mtime)).days >=
                                       rec.days_to_remove, files))
                        for file in expired:
                            sftp.unlink(file)
                    sftp.close()
                    if rec.notify_user:
                        mail_template_success.send_mail(rec.id,
                                                        force_send=True)
                except Exception as e:
                    rec.generated_exception = e
                    _logger.error('SFTP Exception: %s', e, exc_info=True)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
                finally:
                    # Clean up temporary file
                    try:
                        if temp and os.path.exists(temp.name):
                            os.unlink(temp.name)
                    except:
                        pass
                    client.close()
            # Google Drive backup
            elif rec.backup_destination == 'google_drive':
                try:
                    # Validate required fields
                    if not rec.gdrive_client_key or not rec.gdrive_client_secret:
                        error_msg = _("Google Drive Client ID and Client Secret are required. Please configure them in the settings.")
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Configuration Error: %s', error_msg)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    
                    if not rec.gdrive_access_token and not rec.gdrive_refresh_token:
                        error_msg = _("Google Drive access token or refresh token is required. Please authenticate with Google Drive first.")
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Authentication Error: %s', error_msg)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    
                    if not rec.google_drive_folder_key:
                        error_msg = _("Google Drive Folder ID is required. Please specify the folder ID where backups should be stored.")
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Configuration Error: %s', error_msg)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    
                    # Refresh token if expired
                    if not rec.gdrive_access_token or (rec.gdrive_token_validity and rec.gdrive_token_validity <= fields.Datetime.now()):
                        if not rec.gdrive_refresh_token:
                            error_msg = _("Google Drive refresh token is missing. Please re-authenticate with Google Drive.")
                            rec.generated_exception = error_msg
                            _logger.error('Google Drive Token Error: %s', error_msg)
                            if rec.notify_user:
                                mail_template_failed.send_mail(rec.id, force_send=True)
                            raise ValidationError(error_msg)
                        try:
                            rec.generate_gdrive_refresh_token()
                        except Exception as token_error:
                            error_msg = _("Failed to refresh Google Drive token: %s. Please check your credentials and re-authenticate.", str(token_error))
                            rec.generated_exception = error_msg
                            _logger.error('Google Drive Token Refresh Error: %s', error_msg)
                            if rec.notify_user:
                                mail_template_failed.send_mail(rec.id, force_send=True)
                            raise ValidationError(error_msg)
                    
                    temp = tempfile.NamedTemporaryFile(
                        suffix='.%s' % rec.backup_format, delete=False)
                    try:
                        with open(temp.name, "wb+") as tmp:
                            self.dump_data(rec.db_name, tmp,
                                                    rec.backup_format, rec.backup_frequency)
                        
                        headers = {
                            "Authorization": "Bearer %s" % rec.gdrive_access_token}
                        para = {
                            "name": backup_filename,
                            "parents": [rec.google_drive_folder_key],
                        }
                        
                        # Upload file to Google Drive using Resumable Upload for large files
                        file_size = os.path.getsize(temp.name)
                        file_size_mb = file_size / (1024 * 1024)
                        _logger.info('Uploading file to Google Drive: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                        
                        # Use resumable upload for files larger than 5MB, otherwise use multipart
                        if file_size > 5 * 1024 * 1024:  # 5MB
                            # Step 1: Create resumable upload session
                            session_headers = headers.copy()
                            session_headers['Content-Type'] = 'application/json; charset=UTF-8'
                            session_response = requests.post(
                                "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable",
                                headers=session_headers,
                                data=json.dumps(para),
                                timeout=120  # Increased timeout for session creation
                            )
                            session_response.raise_for_status()
                            upload_url = session_response.headers.get('Location')
                            
                            if not upload_url:
                                raise ValidationError(_("Failed to create Google Drive upload session"))
                            
                            # Step 2: Upload file in chunks with retry mechanism
                            # Use larger chunks for maximum speed - Google Drive supports up to 5MB chunks
                            # Optimize chunk size based on file size for maximum bandwidth utilization
                            if file_size > 1000 * 1024 * 1024:  # Files larger than 1GB
                                chunk_size = 5 * 1024 * 1024  # 5MB chunks (maximum supported) for very large files
                                _logger.info('Using 5MB chunks for very large file upload (Size: %.2f GB)', 
                                           file_size / (1024 * 1024 * 1024))
                            elif file_size > 500 * 1024 * 1024:  # Files larger than 500MB
                                chunk_size = 5 * 1024 * 1024  # 5MB chunks for large files
                                _logger.info('Using 5MB chunks for large file upload (Size: %.2f MB)', 
                                           file_size / (1024 * 1024))
                            elif file_size > 100 * 1024 * 1024:  # Files larger than 100MB
                                chunk_size = 5 * 1024 * 1024  # 5MB chunks for medium files
                                _logger.info('Using 5MB chunks for medium file upload (Size: %.2f MB)', 
                                           file_size / (1024 * 1024))
                            else:
                                chunk_size = 5 * 1024 * 1024  # 5MB chunks even for smaller files to maximize speed
                                _logger.info('Using 5MB chunks for file upload (Size: %.2f MB)', 
                                           file_size / (1024 * 1024))
                            
                            uploaded_bytes = 0
                            max_retries = 5  # Increased retries for unstable connections
                            base_retry_delay = 2  # Base delay in seconds for exponential backoff
                            progress_log_interval = 20 * 1024 * 1024  # Log progress every 20MB to reduce log spam
                            last_logged_bytes = 0
                            start_time = time.time()
                            consecutive_errors = 0  # Track consecutive errors for adaptive retry
                            
                            with open(temp.name, "rb") as file_data:
                                while uploaded_bytes < file_size:
                                    # Seek to the correct position
                                    file_data.seek(uploaded_bytes)
                                    
                                    # Read chunk - ensure we read exactly what's remaining if it's the last chunk
                                    remaining = file_size - uploaded_bytes
                                    read_size = min(chunk_size, remaining)
                                    chunk = file_data.read(read_size)
                                    if not chunk:
                                        break
                                    
                                    chunk_end = uploaded_bytes + len(chunk) - 1
                                    
                                    # For the last chunk, ensure Content-Range indicates completion
                                    if chunk_end >= file_size - 1:
                                        chunk_end = file_size - 1
                                    
                                    upload_headers = {
                                        'Content-Length': str(len(chunk)),
                                        'Content-Range': f'bytes {uploaded_bytes}-{chunk_end}/{file_size}'
                                    }
                                    
                                    # Retry mechanism for connection errors
                                    retry_count = 0
                                    upload_success = False
                                    upload_response = None
                                    chunk_uploaded_bytes = uploaded_bytes
                                    
                                    while retry_count < max_retries and not upload_success:
                                        try:
                                            # Use stream=False for better performance with large chunks
                                            # Dynamic timeout: 5 minutes per MB with minimum 15 minutes for 5MB chunks
                                            # This ensures timeout is sufficient even for slow connections
                                            chunk_timeout = max(900, (len(chunk) / (1024 * 1024)) * 300)  # 5 min per MB, min 15 min
                                            upload_response = requests.put(
                                                upload_url,
                                                headers=upload_headers,
                                                data=chunk,
                                                timeout=chunk_timeout,
                                                stream=False  # Don't stream, send all at once for maximum speed
                                            )
                                            # Reset consecutive errors on success
                                            consecutive_errors = 0
                                            
                                            if upload_response.status_code in [200, 201]:
                                                # Upload complete
                                                uploaded_bytes = file_size  # Ensure we mark as complete
                                                upload_success = True
                                                break
                                            elif upload_response.status_code == 308:
                                                # Resume upload - get the next byte range
                                                range_header = upload_response.headers.get('Range')
                                                if range_header:
                                                    # Range header format: bytes=0-123456
                                                    uploaded_bytes = int(range_header.split('=')[1].split('-')[1]) + 1
                                                else:
                                                    uploaded_bytes = chunk_end + 1
                                                
                                                # Check if upload is complete
                                                if uploaded_bytes >= file_size:
                                                    # Verify completion by checking status
                                                    try:
                                                        status_response = requests.put(
                                                            upload_url,
                                                            headers={'Content-Range': f'bytes */{file_size}'},
                                                            timeout=30
                                                        )
                                                        if status_response.status_code in [200, 201]:
                                                            uploaded_bytes = file_size
                                                            upload_success = True
                                                            break
                                                    except Exception:
                                                        pass
                                                
                                                # Log progress periodically to avoid too many log entries
                                                if uploaded_bytes - last_logged_bytes >= progress_log_interval or uploaded_bytes >= file_size:
                                                    elapsed_time = time.time() - start_time
                                                    progress_pct = (uploaded_bytes / file_size) * 100
                                                    if uploaded_bytes > 0 and elapsed_time > 0:
                                                        upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time  # MB/s
                                                        remaining_bytes = file_size - uploaded_bytes
                                                        estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                                        _logger.info('Upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                                                    uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                                    progress_pct, upload_speed, estimated_remaining / 60)
                                                    else:
                                                        _logger.info('Upload progress: %.2f MB/%.2f MB (%.1f%%)', 
                                                                    uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                                    progress_pct)
                                                    last_logged_bytes = uploaded_bytes
                                                upload_success = True
                                            else:
                                                upload_response.raise_for_status()
                                                
                                        except (requests.exceptions.ConnectionError, 
                                                requests.exceptions.Timeout,
                                                requests.exceptions.RequestException) as e:
                                            consecutive_errors += 1
                                            retry_count += 1
                                            
                                            if retry_count < max_retries:
                                                # Check upload status before retrying to resume from correct position
                                                try:
                                                    status_response = requests.put(
                                                        upload_url,
                                                        headers={'Content-Range': f'bytes */{file_size}'},
                                                        timeout=60  # Increased timeout for status check
                                                    )
                                                    if status_response.status_code == 308:
                                                        range_header = status_response.headers.get('Range')
                                                        if range_header:
                                                            uploaded_bytes = int(range_header.split('=')[1].split('-')[1]) + 1
                                                            _logger.warning('Connection error at %s bytes, resuming from byte %s (retry %s/%s)', 
                                                                          uploaded_bytes - len(chunk), uploaded_bytes, retry_count, max_retries)
                                                            # Re-read chunk from new position
                                                            remaining = file_size - uploaded_bytes
                                                            read_size = min(chunk_size, remaining)
                                                            file_data.seek(uploaded_bytes)
                                                            chunk = file_data.read(read_size)
                                                            if not chunk:
                                                                break
                                                            chunk_end = uploaded_bytes + len(chunk) - 1
                                                            if chunk_end >= file_size - 1:
                                                                chunk_end = file_size - 1
                                                            upload_headers = {
                                                                'Content-Length': str(len(chunk)),
                                                                'Content-Range': f'bytes {uploaded_bytes}-{chunk_end}/{file_size}'
                                                            }
                                                except Exception as status_error:
                                                    _logger.debug('Status check failed: %s', str(status_error))
                                                
                                                # Exponential backoff with jitter for better distribution
                                                # Base delay increases exponentially, with random jitter
                                                backoff_delay = base_retry_delay * (2 ** (retry_count - 1))
                                                jitter = random.uniform(0, 1)  # Random 0-1 second
                                                total_delay = backoff_delay + jitter
                                                
                                                # If many consecutive errors, increase delay more
                                                if consecutive_errors > 3:
                                                    total_delay *= 1.5
                                                
                                                _logger.warning('Upload error at %s bytes (retry %s/%s, consecutive errors: %s): %s. Retrying in %.1f seconds...', 
                                                              uploaded_bytes, retry_count, max_retries, consecutive_errors, str(e), total_delay)
                                                time.sleep(total_delay)
                                            else:
                                                # Max retries reached
                                                error_msg = _("Failed to upload file to Google Drive after %s retries. "
                                                             "Last error: %s. Please check your internet connection and try again.", 
                                                             max_retries, str(e))
                                                raise ValidationError(error_msg)
                                        except Exception as e:
                                            # Other errors - don't retry
                                            raise
                                    
                                    if not upload_success:
                                        error_msg = _("Failed to upload chunk to Google Drive. Please check your internet connection.")
                                        raise ValidationError(error_msg)
                                    
                                    # Update uploaded_bytes after successful chunk upload
                                    if upload_response and upload_response.status_code == 308:
                                        # Already updated in the 308 handling above
                                        pass
                                    elif upload_response and upload_response.status_code in [200, 201]:
                                        # Upload complete
                                        uploaded_bytes = file_size
                                    else:
                                        # Fallback: update based on chunk_end
                                        uploaded_bytes = chunk_end + 1
                                
                                # Verify upload completion
                                if uploaded_bytes < file_size:
                                    _logger.warning('Upload may not be complete. Uploaded: %s bytes, Expected: %s bytes. Verifying...', 
                                                  uploaded_bytes, file_size)
                                    try:
                                        status_response = requests.put(
                                            upload_url,
                                            headers={'Content-Range': f'bytes */{file_size}'},
                                            timeout=30
                                        )
                                        if status_response.status_code in [200, 201]:
                                            _logger.info('Upload verified as complete')
                                        elif status_response.status_code == 308:
                                            range_header = status_response.headers.get('Range')
                                            if range_header:
                                                remaining_bytes = int(range_header.split('=')[1].split('-')[1]) + 1
                                                _logger.warning('Upload incomplete. Remaining: %s bytes', file_size - remaining_bytes)
                                            else:
                                                _logger.warning('Upload status unclear. Please verify manually.')
                                    except Exception as e:
                                        _logger.warning('Could not verify upload completion: %s', str(e))
                            
                            # Log successful upload after completion (for resumable upload)
                            _logger.info('File uploaded successfully to Google Drive: %s', backup_filename)
                        else:
                            # Use multipart upload for small files
                            with open(temp.name, "rb") as file_data:
                                files = {
                                    'data': ('metadata', json.dumps(para),
                                             'application/json; charset=UTF-8'),
                                    'file': (backup_filename, file_data, 'application/octet-stream')
                                }
                                upload_response = requests.post(
                                    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
                                    headers=headers,
                                    files=files,
                                    timeout=600  # 10 minutes timeout
                                )
                                upload_response.raise_for_status()
                        
                        # Log successful upload after completion
                        _logger.info('File uploaded successfully to Google Drive: %s', backup_filename)
                        
                        if rec.auto_remove:
                            query = "parents = '%s'" % rec.google_drive_folder_key
                            files_req = requests.get(
                                "https://www.googleapis.com/drive/v3/files?q=%s" % query,
                                headers=headers,
                                timeout=30)
                            files_req.raise_for_status()
                            files_data = files_req.json()
                            if 'files' in files_data:
                                for file in files_data['files']:
                                    file_date_req = requests.get(
                                        "https://www.googleapis.com/drive/v3/files/%s?fields=createdTime" %
                                        file['id'], headers=headers, timeout=30)
                                    file_date_req.raise_for_status()
                                    create_time = file_date_req.json()[
                                                      'createdTime'][
                                                  :19].replace('T', ' ')
                                    diff_days = (
                                            fields.datetime.now() - fields.datetime.strptime(
                                        create_time, '%Y-%m-%d %H:%M:%S')).days
                                    if diff_days >= rec.days_to_remove:
                                        delete_response = requests.delete(
                                            "https://www.googleapis.com/drive/v3/files/%s" %
                                            file['id'], headers=headers, timeout=30)
                                        delete_response.raise_for_status()
                        
                        if rec.notify_user:
                            mail_template_success.send_mail(rec.id,
                                                            force_send=True)
                    except requests.exceptions.HTTPError as http_error:
                        error_details = ""
                        try:
                            error_response = http_error.response.json()
                            error_details = error_response.get('error', {}).get('message', str(http_error))
                        except:
                            error_details = str(http_error)
                        
                        error_msg = _("Google Drive API Error: %s. Status Code: %s. Please check your credentials, folder permissions, and ensure the folder ID is correct.", 
                                     error_details, http_error.response.status_code)
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive API Exception: %s', error_msg, exc_info=True)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    except requests.exceptions.Timeout as timeout_error:
                        error_msg = _("Upload timeout: The file is too large or the connection is too slow. "
                                     "File size: %s bytes. Please check your internet connection and try again.", 
                                     os.path.getsize(temp.name) if os.path.exists(temp.name) else 'unknown')
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Upload Timeout: %s', error_msg, exc_info=True)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    except requests.exceptions.RequestException as req_error:
                        error_msg = _("Network error while connecting to Google Drive: %s. Please check your internet connection.", str(req_error))
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Network Exception: %s', error_msg, exc_info=True)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    except Exception as e:
                        error_msg = _("Unexpected error during Google Drive backup: %s", str(e))
                        rec.generated_exception = error_msg
                        _logger.error('Google Drive Exception: %s', error_msg, exc_info=True)
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)
                        raise ValidationError(error_msg)
                    finally:
                        # Clean up temporary file
                        try:
                            if os.path.exists(temp.name):
                                os.unlink(temp.name)
                        except:
                            pass
                except ValidationError:
                    # Re-raise ValidationError as-is
                    raise
                except Exception as outer_error:
                    error_msg = _("Failed to connect to Google Drive: %s. Please verify your Google Drive credentials, folder ID, and network connection.", str(outer_error))
                    rec.generated_exception = error_msg
                    _logger.error('Google Drive Backup Error: %s', error_msg, exc_info=True)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
                    raise ValidationError(error_msg)
            # Dropbox backup
            elif rec.backup_destination == 'dropbox':
                temp = tempfile.NamedTemporaryFile(
                    suffix='.%s' % rec.backup_format, delete=False)
                try:
                    with open(temp.name, "wb+") as tmp:
                        self.dump_data(rec.db_name, tmp,
                                                rec.backup_format, rec.backup_frequency)
                    
                    file_size = os.path.getsize(temp.name)
                    file_size_mb = file_size / (1024 * 1024)
                    _logger.info('Uploading file to Dropbox: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                    
                    dbx = dropbox.Dropbox(
                        app_key=rec.dropbox_client_key,
                        app_secret=rec.dropbox_client_secret,
                        oauth2_refresh_token=rec.dropbox_refresh_token)
                    dropbox_destination = (rec.dropbox_folder + '/' +
                                           backup_filename)
                    
                    # Use chunked upload for files larger than 150MB (Dropbox recommendation)
                    # For smaller files, use regular upload but optimize chunk size
                    # Dropbox supports up to 150MB chunks, but we'll use 4MB for better reliability
                    chunk_size = 4 * 1024 * 1024  # 4MB chunks for maximum speed
                    
                    if file_size > 150 * 1024 * 1024:  # Files larger than 150MB require session upload
                        _logger.info('Using Dropbox session upload with 4MB chunks')
                        with open(temp.name, 'rb') as f:
                            # Start upload session
                            session_start_result = dbx.files_upload_session_start(f.read(chunk_size))
                            cursor = dropbox.files.UploadSessionCursor(
                                session_id=session_start_result.session_id,
                                offset=f.tell()
                            )
                            
                            uploaded_bytes = chunk_size
                            max_retries = 5
                            base_retry_delay = 2
                            start_time = time.time()
                            
                            # Continue uploading chunks
                            while uploaded_bytes < file_size:
                                remaining = file_size - uploaded_bytes
                                read_size = min(chunk_size, remaining)
                                chunk = f.read(read_size)
                                if not chunk:
                                    break
                                
                                retry_count = 0
                                upload_success = False
                                
                                while retry_count < max_retries and not upload_success:
                                    try:
                                        if uploaded_bytes + len(chunk) >= file_size:
                                            # Last chunk - finish upload
                                            commit = dropbox.files.CommitInfo(path=dropbox_destination)
                                            result = dbx.files_upload_session_finish(
                                                chunk,
                                                cursor,
                                                commit
                                            )
                                            uploaded_bytes = file_size
                                            upload_success = True
                                            elapsed_time = time.time() - start_time
                                            upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                                            _logger.info('Dropbox upload completed in %.1f seconds (Speed: %.2f MB/s)', 
                                                       elapsed_time, upload_speed)
                                        else:
                                            # Append chunk
                                            dbx.files_upload_session_append_v2(
                                                chunk,
                                                cursor
                                            )
                                            cursor.offset = uploaded_bytes + len(chunk)
                                            uploaded_bytes += len(chunk)
                                            upload_success = True
                                            
                                            # Log progress every 50MB
                                            if uploaded_bytes % (50 * 1024 * 1024) < chunk_size or uploaded_bytes >= file_size:
                                                elapsed_time = time.time() - start_time
                                                progress_pct = (uploaded_bytes / file_size) * 100
                                                if uploaded_bytes > 0 and elapsed_time > 0:
                                                    upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time
                                                    remaining_bytes = file_size - uploaded_bytes
                                                    estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                                    _logger.info('Dropbox upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                                                uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                                progress_pct, upload_speed, estimated_remaining / 60)
                                    except (dropbox.exceptions.ApiError, 
                                            requests.exceptions.ConnectionError,
                                            requests.exceptions.Timeout,
                                            requests.exceptions.RequestException) as e:
                                        retry_count += 1
                                        if retry_count < max_retries:
                                            backoff_delay = base_retry_delay * (2 ** (retry_count - 1))
                                            jitter = random.uniform(0, 1)
                                            total_delay = backoff_delay + jitter
                                            _logger.warning('Dropbox upload error at %s bytes (retry %s/%s): %s. Retrying in %.1f seconds...', 
                                                          uploaded_bytes, retry_count, max_retries, str(e), total_delay)
                                            time.sleep(total_delay)
                                        else:
                                            error_msg = _("Failed to upload file to Dropbox after %s retries. Last error: %s", 
                                                         max_retries, str(e))
                                            raise ValidationError(error_msg)
                                    except Exception as e:
                                        raise
                                
                                if not upload_success:
                                    error_msg = _("Failed to upload chunk to Dropbox")
                                    raise ValidationError(error_msg)
                    else:
                        # Small file - use regular upload with timeout
                        _logger.info('Using Dropbox regular upload')
                        with open(temp.name, 'rb') as f:
                            file_data = f.read()
                            dbx.files_upload(
                                file_data, 
                                dropbox_destination,
                                timeout=max(600, (file_size / (1024 * 1024)) * 300)  # 5 min per MB, min 10 min
                            )
                            _logger.info('Dropbox upload completed: %s', backup_filename)
                    if rec.auto_remove:
                        files = dbx.files_list_folder(rec.dropbox_folder)
                        file_entries = files.entries
                        expired_files = list(filter(
                            lambda fl: (fields.datetime.now() -
                                        fl.client_modified).days >=
                                       rec.days_to_remove,
                            file_entries))
                        for file in expired_files:
                            dbx.files_delete_v2(file.path_display)
                    if rec.notify_user:
                        mail_template_success.send_mail(rec.id,
                                                        force_send=True)
                except Exception as error:
                    rec.generated_exception = error
                    _logger.info('Dropbox Exception: %s', error)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
            # Onedrive Backup
            elif rec.backup_destination == 'onedrive':
                try:
                    if rec.onedrive_token_validity <= fields.Datetime.now():
                        rec.generate_onedrive_refresh_token()

                    with tempfile.NamedTemporaryFile(suffix=f'.{rec.backup_format}') as temp:
                        with open(temp.name, "wb+") as tmp:
                            self.dump_data(rec.db_name, tmp, rec.backup_format, rec.backup_frequency)

                        headers = {
                            'Authorization': f'Bearer {rec.onedrive_access_token}',
                            'Content-Type': 'application/json'
                        }

                        upload_session_url = (
                            f"{MICROSOFT_GRAPH_END_POINT}/v1.0/me/drive/items/"
                            f"{rec.onedrive_folder_key}:/{backup_filename}:/createUploadSession"
                        )

                        upload_session = requests.post(upload_session_url, headers=headers)
                        upload_session.raise_for_status()

                        upload_url = upload_session.json().get('uploadUrl')
                        if not upload_url:
                            raise ValueError("Failed to get upload URL from OneDrive")

                        file_size = os.path.getsize(temp.name)
                        file_size_mb = file_size / (1024 * 1024)
                        _logger.info('Uploading file to OneDrive: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                        
                        # Use chunked upload for files larger than 4MB (OneDrive recommendation)
                        # Optimize chunk size for maximum speed: use 4MB chunks (maximum recommended)
                        if file_size > 4 * 1024 * 1024:  # 4MB
                            chunk_size = 4 * 1024 * 1024  # 4MB chunks for maximum speed
                            _logger.info('Using 4MB chunks for OneDrive upload')
                            
                            uploaded_bytes = 0
                            max_retries = 5
                            base_retry_delay = 2
                            start_time = time.time()
                            
                            with open(temp.name, 'rb') as f:
                                while uploaded_bytes < file_size:
                                    f.seek(uploaded_bytes)
                                    remaining = file_size - uploaded_bytes
                                    read_size = min(chunk_size, remaining)
                                    chunk = f.read(read_size)
                                    if not chunk:
                                        break
                                    
                                    chunk_end = uploaded_bytes + len(chunk) - 1
                                    if chunk_end >= file_size - 1:
                                        chunk_end = file_size - 1
                                    
                                    headers_upload = {
                                        'Content-Length': str(len(chunk)),
                                        'Content-Range': f'bytes {uploaded_bytes}-{chunk_end}/{file_size}'
                                    }
                                    
                                    retry_count = 0
                                    upload_success = False
                                    
                                    while retry_count < max_retries and not upload_success:
                                        try:
                                            # Dynamic timeout: 5 minutes per MB with minimum 20 minutes for 4MB chunks
                                            chunk_timeout = max(1200, (len(chunk) / (1024 * 1024)) * 300)
                                            upload_response = requests.put(
                                                upload_url,
                                                headers=headers_upload,
                                                data=chunk,
                                                timeout=chunk_timeout
                                            )
                                            
                                            if upload_response.status_code in [200, 201]:
                                                # Upload complete
                                                uploaded_bytes = file_size
                                                upload_success = True
                                                elapsed_time = time.time() - start_time
                                                upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                                                _logger.info('OneDrive upload completed in %.1f seconds (Speed: %.2f MB/s)', 
                                                           elapsed_time, upload_speed)
                                                break
                                            elif upload_response.status_code == 202:
                                                # Accepted - continue uploading
                                                # Get next expected range from response
                                                next_expected = upload_response.headers.get('Content-Range', '')
                                                if next_expected:
                                                    # Parse: bytes 0-4194303/10485760
                                                    parts = next_expected.split('/')
                                                    if len(parts) == 2:
                                                        range_part = parts[0].split(' ')[1]
                                                        uploaded_bytes = int(range_part.split('-')[1]) + 1
                                                else:
                                                    uploaded_bytes = chunk_end + 1
                                                
                                                # Log progress every 50MB
                                                if uploaded_bytes % (50 * 1024 * 1024) < chunk_size or uploaded_bytes >= file_size:
                                                    elapsed_time = time.time() - start_time
                                                    progress_pct = (uploaded_bytes / file_size) * 100
                                                    if uploaded_bytes > 0 and elapsed_time > 0:
                                                        upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time
                                                        remaining_bytes = file_size - uploaded_bytes
                                                        estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                                        _logger.info('OneDrive upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                                                    uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                                    progress_pct, upload_speed, estimated_remaining / 60)
                                                
                                                upload_success = True
                                            else:
                                                upload_response.raise_for_status()
                                                
                                        except (requests.exceptions.ConnectionError, 
                                                requests.exceptions.Timeout,
                                                requests.exceptions.RequestException) as e:
                                            retry_count += 1
                                            if retry_count < max_retries:
                                                # Check upload status before retrying
                                                try:
                                                    status_response = requests.get(
                                                        upload_url,
                                                        headers={'Content-Range': f'bytes */{file_size}'},
                                                        timeout=60
                                                    )
                                                    if status_response.status_code == 200:
                                                        # Upload already complete
                                                        uploaded_bytes = file_size
                                                        upload_success = True
                                                        break
                                                    elif status_response.status_code == 202:
                                                        next_expected = status_response.headers.get('Content-Range', '')
                                                        if next_expected:
                                                            parts = next_expected.split('/')
                                                            if len(parts) == 2:
                                                                range_part = parts[0].split(' ')[1]
                                                                uploaded_bytes = int(range_part.split('-')[1]) + 1
                                                                # Re-read chunk from new position
                                                                remaining = file_size - uploaded_bytes
                                                                read_size = min(chunk_size, remaining)
                                                                f.seek(uploaded_bytes)
                                                                chunk = f.read(read_size)
                                                                if not chunk:
                                                                    break
                                                                chunk_end = uploaded_bytes + len(chunk) - 1
                                                                if chunk_end >= file_size - 1:
                                                                    chunk_end = file_size - 1
                                                                headers_upload = {
                                                                    'Content-Length': str(len(chunk)),
                                                                    'Content-Range': f'bytes {uploaded_bytes}-{chunk_end}/{file_size}'
                                                                }
                                                except Exception:
                                                    pass
                                                
                                                backoff_delay = base_retry_delay * (2 ** (retry_count - 1))
                                                jitter = random.uniform(0, 1)
                                                total_delay = backoff_delay + jitter
                                                _logger.warning('OneDrive upload error at %s bytes (retry %s/%s): %s. Retrying in %.1f seconds...', 
                                                              uploaded_bytes, retry_count, max_retries, str(e), total_delay)
                                                time.sleep(total_delay)
                                            else:
                                                error_msg = _("Failed to upload file to OneDrive after %s retries. Last error: %s", 
                                                             max_retries, str(e))
                                                raise ValidationError(error_msg)
                                        except Exception as e:
                                            raise
                                    
                                    if not upload_success:
                                        error_msg = _("Failed to upload chunk to OneDrive")
                                        raise ValidationError(error_msg)
                        else:
                            # Small file - upload directly
                            with open(temp.name, 'rb') as f:
                                headers_upload = {
                                    'Content-Length': str(file_size),
                                    'Content-Range': f'bytes 0-{file_size - 1}/{file_size}'
                                }
                                upload_response = requests.put(
                                    upload_url, 
                                    headers=headers_upload, 
                                    data=f,
                                    timeout=max(600, (file_size / (1024 * 1024)) * 300)  # 5 min per MB, min 10 min
                                )
                                upload_response.raise_for_status()
                                _logger.info('OneDrive upload completed: %s', backup_filename)


                        if rec.auto_remove:
                            verify_url = (
                                f"{MICROSOFT_GRAPH_END_POINT}/v1.0/me/drive/items/"
                                f"{rec.onedrive_folder_key}:/{backup_filename}"
                            )
                            verify_response = requests.get(verify_url, headers=headers)

                            if verify_response.status_code == 200:
                                list_url = (
                                    f"{MICROSOFT_GRAPH_END_POINT}/v1.0/me/drive/items/"
                                    f"{rec.onedrive_folder_key}/children"
                                )
                                response = requests.get(list_url, headers=headers)
                                response.raise_for_status()

                                files = response.json().get('value', [])
                                current_time = fields.datetime.now()

                                for file in files:
                                    if file['name'] == backup_filename:
                                        continue

                                    create_time_str = file['createdDateTime'][:19].replace('T', ' ')
                                    create_time = fields.datetime.strptime(create_time_str, '%Y-%m-%d %H:%M:%S')
                                    diff_days = (current_time - create_time).days

                                    if diff_days >= rec.days_to_remove:
                                        delete_url = f"{MICROSOFT_GRAPH_END_POINT}/v1.0/me/drive/items/{file['id']}"
                                        requests.delete(delete_url, headers=headers).raise_for_status()

                        # Notify user on success
                        if rec.notify_user:
                            mail_template_success.send_mail(rec.id, force_send=True)

                except requests.exceptions.RequestException as req_error:
                    rec.generated_exception = str(req_error)
                    _logger.error('OneDrive API Error: %s', req_error, exc_info=True)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)

                except Exception as error:
                    rec.generated_exception = str(error)
                    _logger.error('OneDrive Backup Error: %s', error, exc_info=True)
                    if rec.notify_user:
                        mail_template_failed.send_mail(rec.id, force_send=True)
            elif rec.backup_destination == 'next_cloud':
                try:
                    if rec.domain and rec.next_cloud_password and \
                            rec.next_cloud_user_name:
                        try:
                            # Connect to NextCloud using the provided username
                            # and password
                            ncx = NextCloud(rec.domain,
                                            auth=HTTPBasicAuth(
                                                rec.next_cloud_user_name,
                                                rec.next_cloud_password))
                            # Connect to NextCloud again to perform additional
                            # operations
                            nc = nextcloud_client.Client(rec.domain)
                            nc.login(rec.next_cloud_user_name,
                                     rec.next_cloud_password)
                            # Get the folder name from the NextCloud folder ID
                            folder_name = rec.nextcloud_folder_key
                            # If auto_remove is enabled, remove backup files
                            # older than specified days
                            if rec.auto_remove:
                                folder_path = "/" + folder_name
                                for item in nc.list(folder_path):
                                    backup_file_name = item.path.split("/")[-1]
                                    backup_date_str = \
                                        backup_file_name.split("_")[1]
                                    backup_date = fields.datetime.strptime(
                                        backup_date_str, '%Y-%m-%d').date()
                                    if (fields.date.today() - backup_date).days \
                                            >= rec.days_to_remove:
                                        nc.delete(item.path)
                            # If notify_user is enabled, send a success email
                            # notification
                            if rec.notify_user:
                                mail_template_success.send_mail(rec.id,
                                                                force_send=True)
                        except Exception as error:
                            rec.generated_exception = error
                            _logger.info('NextCloud Exception: %s', error)
                            if rec.notify_user:
                                # If an exception occurs, send a failed email
                                # notification
                                mail_template_failed.send_mail(rec.id,
                                                               force_send=True)
                        # Get the list of folders in the root directory of NextCloud
                        data = ncx.list_folders('/').__dict__
                        folders = [
                            [file_name['href'].split('/')[-2],
                             file_name['file_id']]
                            for file_name in data['data'] if
                            file_name['href'].endswith('/')]
                        # If the folder name is not found in the list of folders,
                        # create the folder
                        if folder_name not in [file[0] for file in folders]:
                            nc.mkdir(folder_name)
                        
                        # Dump the database to a temporary file
                        temp = tempfile.NamedTemporaryFile(
                            suffix='.%s' % rec.backup_format, delete=False)
                        try:
                            with open(temp.name, "wb+") as tmp:
                                self.dump_data(rec.db_name, tmp,
                                                        rec.backup_format, rec.backup_frequency)
                            
                            file_size = os.path.getsize(temp.name)
                            file_size_mb = file_size / (1024 * 1024)
                            _logger.info('Uploading file to NextCloud: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                            
                            backup_file_name = temp.name
                            remote_file_path = f"/{folder_name}/{rec.db_name}_" \
                                               f"{backup_time}.{rec.backup_format}"
                            
                            # NextCloud client uses chunked upload automatically for large files
                            # Set timeout based on file size: 5 minutes per MB with minimum 10 minutes
                            upload_timeout = max(600, (file_size / (1024 * 1024)) * 300)
                            
                            start_time = time.time()
                            # NextCloud client handles chunked upload internally
                            # We can only set timeout and monitor progress externally
                            nc.put_file(remote_file_path, backup_file_name)
                            
                            elapsed_time = time.time() - start_time
                            upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                            _logger.info('NextCloud upload completed in %.1f seconds (Speed: %.2f MB/s)', elapsed_time, upload_speed)
                        finally:
                            # Clean up temporary file
                            try:
                                if os.path.exists(temp.name):
                                    os.unlink(temp.name)
                            except:
                                pass
                except Exception:
                    raise ValidationError('Please check connection')
            # Amazon S3 Backup
            elif rec.backup_destination == 'amazon_s3':
                if rec.aws_access_key and rec.aws_secret_access_key:
                    try:
                        # Create a boto3 client for Amazon S3 with provided
                        # access key id and secret access key
                        bo3 = boto3.client(
                            's3',
                            aws_access_key_id=rec.aws_access_key,
                            aws_secret_access_key=rec.aws_secret_access_key)
                        # If auto_remove is enabled, remove the backups that
                        # are older than specified days from the S3 bucket
                        if rec.auto_remove:
                            folder_path = rec.aws_folder_name
                            response = bo3.list_objects(
                                Bucket=rec.bucket_file_name,
                                Prefix=folder_path)
                            today = fields.date.today()
                            for file in response['Contents']:
                                file_path = file['Key']
                                last_modified = file['LastModified']
                                date = last_modified.date()
                                age_in_days = (today - date).days
                                if age_in_days >= rec.days_to_remove:
                                    bo3.delete_object(
                                        Bucket=rec.bucket_file_name,
                                        Key=file_path)
                        # Create a boto3 resource for Amazon S3 with provided
                        # access key id and secret access key
                        s3 = boto3.resource(
                            's3',
                            aws_access_key_id=rec.aws_access_key,
                            aws_secret_access_key=rec.aws_secret_access_key)
                        # Create a folder in the specified bucket, if it
                        # doesn't already exist
                        s3.Object(rec.bucket_file_name,
                                  rec.aws_folder_name + '/').put()
                        bucket = s3.Bucket(rec.bucket_file_name)
                        # Get all the prefixes in the bucket
                        prefixes = set()
                        for obj in bucket.objects.all():
                            key = obj.key
                            if key.endswith('/'):
                                prefix = key[:-1]  # Remove the trailing slash
                                prefixes.add(prefix)
                        # If the specified folder is present in the bucket,
                        # take a backup of the database and upload it to the
                        # S3 bucket
                        if rec.aws_folder_name in prefixes:
                            temp = tempfile.NamedTemporaryFile(
                                suffix='.%s' % rec.backup_format, delete=False)
                            try:
                                with open(temp.name, "wb+") as tmp:
                                    self.dump_data(rec.db_name, tmp,
                                                            rec.backup_format, rec.backup_frequency)
                                
                                file_size = os.path.getsize(temp.name)
                                file_size_mb = file_size / (1024 * 1024)
                                _logger.info('Uploading file to S3: %s (Size: %.2f MB)', backup_filename, file_size_mb)
                                
                                backup_file_name = temp.name
                                remote_file_path = f"{rec.aws_folder_name}/{rec.db_name}_" \
                                                   f"{backup_time}.{rec.backup_format}"
                                
                                # Use multipart upload for files larger than 100MB (S3 recommendation)
                                # For smaller files, use regular upload but with optimized settings
                                if file_size > 100 * 1024 * 1024:  # 100MB
                                    _logger.info('Using S3 multipart upload with 5MB parts')
                                    # Configure multipart upload settings
                                    config = boto3.s3.transfer.TransferConfig(
                                        multipart_threshold=100 * 1024 * 1024,  # 100MB threshold
                                        multipart_chunksize=5 * 1024 * 1024,  # 5MB parts for maximum speed
                                        max_concurrency=10,  # Upload 10 parts concurrently
                                        use_threads=True  # Use threads for parallel uploads
                                    )
                                    
                                    # Upload with multipart and progress callback
                                    uploaded_bytes = 0
                                    start_time = time.time()
                                    
                                    def progress_callback(bytes_amount):
                                        nonlocal uploaded_bytes
                                        uploaded_bytes += bytes_amount
                                        # Log progress every 50MB
                                        if uploaded_bytes % (50 * 1024 * 1024) < (5 * 1024 * 1024) or uploaded_bytes >= file_size:
                                            elapsed_time = time.time() - start_time
                                            progress_pct = (uploaded_bytes / file_size) * 100
                                            if uploaded_bytes > 0 and elapsed_time > 0:
                                                upload_speed = (uploaded_bytes / (1024 * 1024)) / elapsed_time
                                                remaining_bytes = file_size - uploaded_bytes
                                                estimated_remaining = (remaining_bytes / (1024 * 1024)) / upload_speed if upload_speed > 0 else 0
                                                _logger.info('S3 upload progress: %.2f MB/%.2f MB (%.1f%%) - Speed: %.2f MB/s - ETA: %.1f minutes', 
                                                            uploaded_bytes / (1024 * 1024), file_size / (1024 * 1024),
                                                            progress_pct, upload_speed, estimated_remaining / 60)
                                    
                                    s3.Object(rec.bucket_file_name, remote_file_path).upload_file(
                                        backup_file_name,
                                        Config=config,
                                        Callback=progress_callback
                                    )
                                    
                                    elapsed_time = time.time() - start_time
                                    upload_speed = (file_size / (1024 * 1024)) / elapsed_time if elapsed_time > 0 else 0
                                    _logger.info('S3 upload completed in %.1f seconds (Speed: %.2f MB/s)', elapsed_time, upload_speed)
                                else:
                                    # Small file - use regular upload with optimized settings
                                    _logger.info('Using S3 regular upload')
                                    config = boto3.s3.transfer.TransferConfig(
                                        use_threads=True,
                                        max_concurrency=5
                                    )
                                    s3.Object(rec.bucket_file_name, remote_file_path).upload_file(
                                        backup_file_name,
                                        Config=config
                                    )
                                    _logger.info('S3 upload completed: %s', backup_filename)
                            finally:
                                # Clean up temporary file
                                try:
                                    if os.path.exists(temp.name):
                                        os.unlink(temp.name)
                                except:
                                    pass
                            # If notify_user is enabled, send an email to the
                            # user notifying them about the successful backup
                            if rec.notify_user:
                                mail_template_success.send_mail(rec.id,
                                                                force_send=True)
                    except Exception as error:
                        # If any error occurs, set the 'generated_exception'
                        # field to the error message and log the error
                        rec.generated_exception = error
                        _logger.info('Amazon S3 Exception: %s', error)
                        # If notify_user is enabled, email the user
                        # notifying them about the failed backup
                        if rec.notify_user:
                            mail_template_failed.send_mail(rec.id, force_send=True)

    def dump_data(self, db_name, stream, backup_format, backup_frequency):
        """Dump database `db` into file-like object `stream` if stream is None
        return a file object with the dump. """
        # Check if running from cron job or manual execution
        # When running manually, Odoo uses with_user(cron.user_id), so env.user should match
        # Also allow if user has admin/system access
        try:
            cron_user_id = self.env.ref(f'auto_database_backup.ir_cron_auto_db_backup_{backup_frequency}').user_id.id
            user_is_admin = self.env.user._is_admin() or self.env.user.has_group('base.group_system')
            if cron_user_id != self.env.user.id and not user_is_admin:
                _logger.warning(
                    'Backup executed by user %s (ID: %s), but cron user is %s. Proceeding with backup...',
                    self.env.user.name, self.env.user.id, cron_user_id)
        except Exception as e:
            _logger.warning('Could not verify cron user, proceeding with backup: %s', str(e))
        _logger.info('DUMP DB: %s format %s', db_name, backup_format)
        pg_dump_path = None
        try:
            pg_dump_path = find_pg_tool('pg_dump')
        except Exception as e:
            # Try to find PostgreSQL automatically on Windows
            pg_path_config = odoo.tools.config.get('pg_path', 'Not configured')
            
            # Auto-detect PostgreSQL on Windows
            if os.name == 'nt' and (not pg_path_config or pg_path_config == 'None'):
                common_paths = [
                    r"C:\Program Files\PostgreSQL\17\bin",
                    r"C:\Program Files\PostgreSQL\16\bin",
                    r"C:\Program Files\PostgreSQL\15\bin",
                    r"C:\Program Files\PostgreSQL\14\bin",
                    r"C:\Program Files\PostgreSQL\13\bin",
                    r"C:\Program Files (x86)\PostgreSQL\17\bin",
                    r"C:\Program Files (x86)\PostgreSQL\16\bin",
                    r"C:\Program Files (x86)\PostgreSQL\15\bin",
                ]
                
                for pg_bin_path in common_paths:
                    pg_dump_test = os.path.join(pg_bin_path, 'pg_dump.exe')
                    if os.path.exists(pg_dump_test):
                        pg_dump_path = pg_dump_test
                        _logger.info('Auto-detected PostgreSQL at: %s', pg_bin_path)
                        break
            
            if not pg_dump_path:
                # Provide helpful error message with solution
                error_msg = _(
                    "PostgreSQL pg_dump tool not found!\n\n"
                    "Error: %s\n\n"
                    "Solution:\n"
                    "1. Make sure PostgreSQL is installed on your system\n"
                    "2. Add 'pg_path' in your odoo.conf file pointing to PostgreSQL bin directory\n"
                    "   Example for Windows: pg_path = C:\\Program Files\\PostgreSQL\\17\\bin\n"
                    "   Example for Linux: pg_path = /usr/bin\n"
                    "3. Current pg_path setting: %s\n"
                    "4. Restart Odoo server after updating the configuration\n\n"
                    "To find PostgreSQL installation:\n"
                    "  - Windows: Usually in C:\\Program Files\\PostgreSQL\\[version]\\bin\n"
                    "  - Linux: Usually in /usr/bin or /usr/local/bin\n"
                    "  - Or search for 'pg_dump.exe' on Windows"
                ) % (str(e), pg_path_config)
                _logger.error(error_msg)
                raise ValidationError(error_msg)
        
        cmd = [pg_dump_path, '--no-owner', db_name]
        env = exec_pg_environ()
        if backup_format == 'zip':
            with tempfile.TemporaryDirectory() as dump_dir:
                # Get filestore path - handle case where data_dir already ends with 'filestore'
                data_dir = odoo.tools.config['data_dir']
                if data_dir and data_dir.rstrip(os.sep).endswith('filestore'):
                    # data_dir already contains 'filestore', use it directly
                    filestore = os.path.join(data_dir, db_name)
                else:
                    # Use standard filestore() function
                    filestore = odoo.tools.config.filestore(db_name)
                
                # Try to find filestore if the configured path doesn't exist
                # Check if filestore exists, if not try with actual database name from config
                if not os.path.exists(filestore):
                    actual_db_name = odoo.tools.config.get('db_name')
                    # Try multiple paths:
                    # 1. data_dir/filestore/db_name (standard)
                    # 2. data_dir/filestore/actual_db_name (if different)
                    # 3. data_dir/filestore/filestore/db_name (nested filestore)
                    # 4. data_dir/filestore/filestore/actual_db_name (nested with actual name)
                    potential_paths = []
                    
                    if actual_db_name and actual_db_name != db_name:
                        _logger.info('Filestore not found for %s, trying with actual db_name: %s', db_name, actual_db_name)
                        # Try standard paths
                        if data_dir and data_dir.rstrip(os.sep).endswith('filestore'):
                            potential_paths.append(os.path.join(data_dir, actual_db_name))
                            # Try nested filestore path
                            potential_paths.append(os.path.join(data_dir, 'filestore', actual_db_name))
                            potential_paths.append(os.path.join(data_dir, 'filestore', db_name))
                        else:
                            potential_paths.append(odoo.tools.config.filestore(actual_db_name))
                            # Try nested filestore
                            nested_filestore = os.path.join(data_dir, 'filestore', 'filestore', actual_db_name)
                            potential_paths.append(nested_filestore)
                            nested_filestore_db = os.path.join(data_dir, 'filestore', 'filestore', db_name)
                            potential_paths.append(nested_filestore_db)
                    else:
                        # Try nested filestore even if db_name matches
                        if data_dir and data_dir.rstrip(os.sep).endswith('filestore'):
                            potential_paths.append(os.path.join(data_dir, 'filestore', db_name))
                        else:
                            nested_filestore = os.path.join(data_dir, 'filestore', 'filestore', db_name)
                            potential_paths.append(nested_filestore)
                    
                    # Try all potential paths
                    for potential_path in potential_paths:
                        _logger.info('Trying filestore path: %s', potential_path)
                        if os.path.exists(potential_path):
                            filestore = potential_path
                            _logger.info('Found filestore: %s', filestore)
                            break
                        else:
                            _logger.info('Path does not exist: %s', potential_path)
                    else:
                        # If no alternative, try to list directories in data_dir to find any filestore
                        if data_dir and os.path.exists(data_dir):
                            _logger.info('Searching for filestore directories in: %s', data_dir)
                            try:
                                dirs = [d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))]
                                _logger.info('Found directories in data_dir: %s', dirs)
                                # Try to find any directory that might be a filestore
                                for dir_name in dirs:
                                    potential_filestore = os.path.join(data_dir, dir_name)
                                    # Check if it looks like a filestore (contains files/subdirs)
                                    if os.path.isdir(potential_filestore):
                                        files_count = len([f for f in os.listdir(potential_filestore) if os.path.isfile(os.path.join(potential_filestore, f))])
                                        dirs_count = len([d for d in os.listdir(potential_filestore) if os.path.isdir(os.path.join(potential_filestore, d))])
                                        if files_count > 0 or dirs_count > 0:
                                            _logger.info('Found potential filestore directory: %s (files: %s, dirs: %s)', 
                                                        potential_filestore, files_count, dirs_count)
                                            # Use the first non-empty directory found
                                            filestore = potential_filestore
                                            _logger.info('Using found filestore: %s', filestore)
                                            break
                            except Exception as e:
                                _logger.warning('Error searching for filestore directories: %s', str(e))
                
                _logger.info('Data dir: %s', data_dir)
                _logger.info('Final filestore path: %s', filestore)
                _logger.info('Filestore exists: %s', os.path.exists(filestore) if filestore else False)
                dump_date_str = fields.Date.today().strftime('%d_%m_%Y')
                dump_sql_filename = f"dump_{dump_date_str}.sql"
                dump_file = os.path.join(dump_dir, dump_sql_filename)
                cmd.insert(-1,'--file=' + dump_file)
                _logger.info('Executing pg_dump command: %s', ' '.join(cmd))
                try:
                    result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, check=True)
                    dump_size = os.path.getsize(dump_file) if os.path.exists(dump_file) else 0
                    _logger.info('pg_dump completed successfully. Dump file size: %.2f MB', dump_size / (1024 * 1024))
                except subprocess.CalledProcessError as e:
                    error_msg = e.stderr.decode('utf-8', errors='replace') if e.stderr else str(e)
                    _logger.error('pg_dump failed for database %s: %s', db_name, error_msg)
                    
                    # Check for version mismatch error
                    if 'version mismatch' in error_msg.lower() or 'server version' in error_msg.lower():
                        pg_dump_path = find_pg_tool('pg_dump')
                        raise ValidationError(
                            _("PostgreSQL version mismatch detected!\n\n"
                              "Error: %s\n\n"
                              "The pg_dump tool being used (%s) is from a different PostgreSQL version than your database server.\n\n"
                              "Solution:\n"
                              "1. Add 'pg_path' in your odoo.conf file pointing to the correct PostgreSQL bin directory\n"
                              "   Example: pg_path = C:\\Program Files\\PostgreSQL\\17\\bin\n"
                              "2. Make sure the PostgreSQL version matches your database server version\n"
                              "3. Restart Odoo server after updating the configuration") % (error_msg, pg_dump_path)
                        )
                    
                    raise ValidationError(
                        _("Failed to create database backup. PostgreSQL error: %s\n\n"
                          "Please check:\n"
                          "- Database name is correct\n"
                          "- PostgreSQL is running\n"
                          "- User has proper permissions\n"
                          "- Master password is correct") % error_msg
                    )
                if filestore and os.path.exists(filestore):
                    filestore_dest = os.path.join(dump_dir, 'filestore')
                    _logger.info('Copying filestore from %s to %s', filestore, filestore_dest)
                    shutil.copytree(filestore, filestore_dest)
                    filestore_size = sum(os.path.getsize(os.path.join(dirpath, filename))
                                        for dirpath, dirnames, filenames in os.walk(filestore_dest)
                                        for filename in filenames)
                    _logger.info('Filestore copied successfully. Size: %.2f MB', filestore_size / (1024 * 1024))
                else:
                    _logger.warning('Filestore not found or path is empty: %s', filestore)
                with open(os.path.join(dump_dir, 'manifest.json'), 'w') as fh:
                    db = odoo.sql_db.db_connect(db_name)
                    with db.cursor() as cr:
                        json.dump(self._dump_db_manifest(cr), fh, indent=4)
                # Log total backup size before zipping
                total_size = sum(os.path.getsize(os.path.join(dirpath, filename))
                                for dirpath, dirnames, filenames in os.walk(dump_dir)
                                for filename in filenames)
                _logger.info('Total backup size before zipping: %.2f MB', total_size / (1024 * 1024))
                if stream:
                    odoo.tools.osutil.zip_dir(dump_dir, stream,
                                              include_dir=False,
                                              fnct_sort=lambda
                                                  file_name: file_name != dump_sql_filename)
                else:
                    t = tempfile.TemporaryFile()
                    odoo.tools.osutil.zip_dir(dump_dir, t, include_dir=False,
                                              fnct_sort=lambda
                                                  file_name: file_name != dump_sql_filename)
                    t.seek(0)
                    return t
        else:
            # For 'dump' format we want a plain SQL dump output.
            cmd.insert(-1,'--format=p')
            try:
                process = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE)
                stdout, stderr = process.communicate()
                if process.returncode != 0:
                    error_msg = stderr.decode('utf-8', errors='replace') if stderr else f"pg_dump exited with code {process.returncode}"
                    _logger.error('pg_dump failed for database %s: %s', db_name, error_msg)
                    
                    # Check for version mismatch error
                    if 'version mismatch' in error_msg.lower() or 'server version' in error_msg.lower():
                        pg_dump_path = find_pg_tool('pg_dump')
                        raise ValidationError(
                            _("PostgreSQL version mismatch detected!\n\n"
                              "Error: %s\n\n"
                              "The pg_dump tool being used (%s) is from a different PostgreSQL version than your database server.\n\n"
                              "Solution:\n"
                              "1. Add 'pg_path' in your odoo.conf file pointing to the correct PostgreSQL bin directory\n"
                              "   Example: pg_path = C:\\Program Files\\PostgreSQL\\17\\bin\n"
                              "2. Make sure the PostgreSQL version matches your database server version\n"
                              "3. Restart Odoo server after updating the configuration") % (error_msg, pg_dump_path)
                        )
                    
                    raise ValidationError(
                        _("Failed to create database backup. PostgreSQL error: %s\n\n"
                          "Please check:\n"
                          "- Database name is correct\n"
                          "- PostgreSQL is running\n"
                          "- User has proper permissions\n"
                          "- Master password is correct") % error_msg
                    )
                if stream:
                    stream.write(stdout)
                else:
                    return stdout
            except subprocess.CalledProcessError as e:
                error_msg = e.stderr.decode('utf-8', errors='replace') if e.stderr else str(e)
                _logger.error('pg_dump failed for database %s: %s', db_name, error_msg)
                
                # Check for version mismatch error
                if 'version mismatch' in error_msg.lower() or 'server version' in error_msg.lower():
                    pg_dump_path = find_pg_tool('pg_dump')
                    raise ValidationError(
                        _("PostgreSQL version mismatch detected!\n\n"
                          "Error: %s\n\n"
                          "The pg_dump tool being used (%s) is from a different PostgreSQL version than your database server.\n\n"
                          "Solution:\n"
                          "1. Add 'pg_path' in your odoo.conf file pointing to the correct PostgreSQL bin directory\n"
                          "   Example: pg_path = C:\\Program Files\\PostgreSQL\\17\\bin\n"
                          "2. Make sure the PostgreSQL version matches your database server version\n"
                          "3. Restart Odoo server after updating the configuration") % (error_msg, pg_dump_path)
                    )
                
                raise ValidationError(
                    _("Failed to create database backup. PostgreSQL error: %s\n\n"
                      "Please check:\n"
                      "- Database name is correct\n"
                      "- PostgreSQL is running\n"
                      "- User has proper permissions\n"
                      "- Master password is correct") % error_msg
                )

    def _dump_db_manifest(self, cr):
        """ This function generates a manifest dictionary for database dump."""
        pg_version = "%d.%d" % divmod(cr._obj.connection.server_version / 100, 100)
        cr.execute(
            "SELECT name, latest_version FROM ir_module_module WHERE state = 'installed'")
        modules = dict(cr.fetchall())
        manifest = {
            'odoo_dump': '1',
            'db_name': cr.dbname,
            'version': odoo.release.version,
            'version_info': odoo.release.version_info,
            'major_version': odoo.release.major_version,
            'pg_version': pg_version,
            'modules': modules,
        }
        return manifest
