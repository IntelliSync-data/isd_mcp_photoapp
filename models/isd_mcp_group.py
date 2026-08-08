from odoo import fields, models


class IsdMcpGroup(models.Model):
    _name = 'isd.mcp.group'
    _description = 'PhotoApp - Khu vực'
    _order = 'name'

    external_id = fields.Integer(string='ID (Backend)', index=True, readonly=True)
    name = fields.Char(string='Tên khu vực', required=True)
    address = fields.Char(string='Địa chỉ')
    photo_app_ids = fields.One2many('isd.mcp.photo.app', 'group_id', string='Danh sách máy')
    photo_app_count = fields.Integer(string='Số máy', compute='_compute_photo_app_count')

    def _compute_photo_app_count(self):
        for rec in self:
            rec.photo_app_count = len(rec.photo_app_ids)
