from odoo import fields, models


class IsdMcpPhotoApp(models.Model):
    _name = 'isd.mcp.photo.app'
    _description = 'PhotoApp - Máy chụp ảnh'
    _order = 'name'

    external_id = fields.Integer(string='ID (Backend)', index=True, readonly=True)
    name = fields.Char(string='Tên máy', required=True)
    code = fields.Char(string='Mã máy')
    status = fields.Selection([
        ('not_yet', 'Chưa cài đặt'),
        ('installed', 'Đã cài đặt'),
    ], string='Trạng thái')
    group_id = fields.Many2one('isd.mcp.group', string='Khu vực', ondelete='set null')
    max_prints = fields.Integer(string='Giới hạn in')
    printer_paper_count = fields.Integer(string='Giấy còn lại')
    transaction_ids = fields.One2many('isd.mcp.transaction', 'photo_app_id', string='Giao dịch')
    transaction_count = fields.Integer(string='Số giao dịch', compute='_compute_transaction_count')
    last_synced = fields.Datetime(string='Đồng bộ lần cuối', readonly=True)

    def _compute_transaction_count(self):
        for rec in self:
            rec.transaction_count = len(rec.transaction_ids)
