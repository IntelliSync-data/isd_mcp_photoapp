from odoo import fields, models


class IsdMcpTransaction(models.Model):
    _name = 'isd.mcp.transaction'
    _description = 'PhotoApp - Giao dịch'
    _order = 'date desc'

    external_id = fields.Integer(string='ID (Backend)', index=True, readonly=True)
    photo_app_id = fields.Many2one('isd.mcp.photo.app', string='Máy', ondelete='set null')
    group_id = fields.Many2one(
        'isd.mcp.group', string='Khu vực',
        related='photo_app_id.group_id', store=True
    )
    date = fields.Datetime(string='Ngày giao dịch')
    price = fields.Float(string='Giá niêm yết', digits=(16, 0))
    real_price = fields.Float(string='Thực nhận', digits=(16, 0))
    quantity = fields.Integer(string='Số lượng')
    status = fields.Selection([
        ('draft', 'Nháp'),
        ('active', 'Hoàn thành'),
        ('cancelled', 'Huỷ'),
    ], string='Trạng thái')
    payment_provider = fields.Selection([
        ('cash', 'Tiền mặt'),
        ('momo', 'MoMo'),
        ('zalopay', 'ZaloPay'),
        ('transfer', 'Chuyển khoản'),
        ('topup', 'Nạp tiền'),
        ('free', 'Miễn phí'),
    ], string='Kênh thanh toán')
    promotion_code = fields.Char(string='Mã khuyến mãi')
