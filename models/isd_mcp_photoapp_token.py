import secrets
import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class IsdMcpPhotoappToken(models.Model):
    _name = 'isd.mcp.photoapp.token'
    _description = 'PhotoApp MCP Access Token'
    _order = 'expires_date desc'

    name = fields.Char(string='Tên', required=True)
    token = fields.Char(string='Token', readonly=True, copy=False)
    expires_date = fields.Date(string='Hết hạn ngày', required=True)
    is_active = fields.Boolean(string='Đang hoạt động', default=True)
    mcp_url = fields.Char(string='MCP URL', compute='_compute_mcp_url')
    status = fields.Char(string='Trạng thái', compute='_compute_status')

    @api.depends('token')
    def _compute_mcp_url(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        for rec in self:
            if rec.token:
                rec.mcp_url = f"{base_url}/mcp/photoapp/sse?token={rec.token}"
            else:
                rec.mcp_url = ''

    @api.depends('is_active', 'expires_date')
    def _compute_status(self):
        today = fields.Date.today()
        for rec in self:
            if not rec.is_active:
                rec.status = 'Đã vô hiệu'
            elif rec.expires_date and rec.expires_date < today:
                rec.status = 'Hết hạn'
            else:
                rec.status = 'Đang hoạt động'

    def action_generate_token(self):
        self.ensure_one()
        self.token = secrets.token_urlsafe(32)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': 'Token đã được tạo! Copy MCP URL để gắn vào Claude.',
                'type': 'success',
                'sticky': True,
            },
        }

    def action_revoke(self):
        self.ensure_one()
        self.is_active = False
