import boto3
import base64
import uuid
from odoo import models, fields, api
from odoo.tools import config

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    image_s3_url = fields.Char("S3 Image URL", readonly=True)

    def _upload_image_to_s3(self, image_base64):
        if not image_base64 or not isinstance(image_base64, str):
            return None

        access_key = config.get('aws_access_key_id')
        secret_key = config.get('aws_secret_access_key')
        bucket_name = config.get('aws_bucket_name')
        region = config.get('aws_region')

        if not all([access_key, secret_key, bucket_name, region]):
            raise ValueError("Missing AWS configuration in odoo.conf")

        s3 = boto3.client('s3',
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )

        key = f'products/{uuid.uuid4()}.jpg'
        s3.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=base64.b64decode(image_base64),
            ContentType='image/jpeg',
        )

        return f'https://s3.{region}.amazonaws.com/{bucket_name}/{key}'

    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            image_base64 = vals.get('image_1920')
            if image_base64 and isinstance(image_base64, str):
                vals['image_s3_url'] = self._upload_image_to_s3(image_base64)
        return super().create(vals_list)
    
    def write(self, vals):
        result = super().write(vals)
        image_base64 = vals.get('image_1920')
        if image_base64 and isinstance(image_base64, str):
            for rec in self:
                rec.image_s3_url = rec._upload_image_to_s3(image_base64)
        return result