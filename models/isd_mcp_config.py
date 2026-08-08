import logging
import requests
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class IsdMcpConfig(models.Model):
    _name = 'isd.mcp.photoapp.config'
    _description = 'PhotoApp Backend Configuration'

    name = fields.Char(string='Tên cấu hình', default='PhotoApp Config', required=True)
    backend_url = fields.Char(
        string='Backend URL', required=True,
        help='Ví dụ: https://api.photoapp.example.com'
    )
    api_username = fields.Char(string='Username', required=True)
    api_password = fields.Char(string='Password', required=True)
    token_duration_hours = fields.Integer(
        string='Thời hạn token (giờ)', default=8,
    )

    # Token — chỉ admin hệ thống thấy
    access_token = fields.Char(
        string='Access Token',
        groups='base.group_system',
        copy=False,
        readonly=True,
    )
    token_expiry = fields.Datetime(
        string='Token hết hạn lúc',
        groups='base.group_system',
        copy=False,
        readonly=True,
    )
    token_status = fields.Char(
        string='Trạng thái token',
        compute='_compute_token_status',
    )

    @api.depends('access_token', 'token_expiry')
    def _compute_token_status(self):
        now = fields.Datetime.now()
        for rec in self:
            if not rec.access_token:
                rec.token_status = 'Chưa có token'
            elif not rec.token_expiry or rec.token_expiry <= now:
                rec.token_status = 'Hết hạn'
            else:
                remaining = rec.token_expiry - now
                hours = int(remaining.total_seconds() // 3600)
                minutes = int((remaining.total_seconds() % 3600) // 60)
                rec.token_status = f'Còn hiệu lực ({hours}h {minutes}m)'

    def action_generate_token(self):
        self.ensure_one()
        url = f"{self.backend_url.rstrip('/')}/api/v1/auth/login"
        try:
            response = requests.post(
                url,
                json={'username': self.api_username, 'password': self.api_password},
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            token = data.get('access_token')
            if not token:
                raise UserError(f'API không trả về access_token. Response: {data}')

            self.write({
                'access_token': token,
                'token_expiry': fields.Datetime.now() + timedelta(hours=self.token_duration_hours),
            })
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'message': 'Token đã được tạo thành công!',
                    'type': 'success',
                    'sticky': False,
                },
            }
        except requests.exceptions.HTTPError as e:
            raise UserError(f'Lỗi HTTP {e.response.status_code}: {e.response.text}')
        except requests.exceptions.RequestException as e:
            raise UserError(f'Lỗi kết nối tới backend: {str(e)}')

    def _get_valid_token(self):
        """Trả về token hợp lệ, tự renew nếu hết hạn hoặc sắp hết (buffer 5 phút)."""
        self.ensure_one()
        buffer = timedelta(minutes=5)
        now = fields.Datetime.now()
        if (
            not self.access_token
            or not self.token_expiry
            or self.token_expiry - buffer <= now
        ):
            _logger.info('ISD MCP: Token hết hạn hoặc chưa có, đang tự động renew...')
            self.action_generate_token()
        return self.access_token

    def _get_headers(self):
        token = self._get_valid_token()
        return {
            'Authorization': token,
            'Content-Type': 'application/json',
        }

    def _api_get(self, endpoint, params=None):
        self.ensure_one()
        url = f"{self.backend_url.rstrip('/')}{endpoint}"
        try:
            response = requests.get(
                url, headers=self._get_headers(), params=params, timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                # Token bị revoke phía server, xóa để force renew lần sau
                self.sudo().write({'access_token': False, 'token_expiry': False})
                raise UserError('Token không hợp lệ. Vui lòng nhấn "Generate Token" lại.')
            raise UserError(f'Lỗi API {e.response.status_code}: {e.response.text}')
        except requests.exceptions.RequestException as e:
            raise UserError(f'Lỗi kết nối: {str(e)}')

    def _api_get_all(self, endpoint, extra_params=None):
        """Lấy tất cả items qua phân trang."""
        self.ensure_one()
        params = {'page': 1, 'page_size': 200}
        if extra_params:
            params.update(extra_params)

        all_items = []
        while True:
            data = self._api_get(endpoint, params=params)
            items = data.get('items', [])
            all_items.extend(items)
            if len(all_items) >= data.get('total', 0):
                break
            params['page'] += 1
        return all_items

    @api.model
    def get_config(self):
        config = self.search([], limit=1)
        if not config:
            raise UserError(
                'Chưa cấu hình PhotoApp backend. Vui lòng vào PhotoApp > Cấu hình.'
            )
        return config

    @api.model
    def get_singleton(self):
        """Trả về record config duy nhất, tạo mới nếu chưa có."""
        config = self.search([], limit=1)
        if not config:
            config = self.create({'name': 'PhotoApp Config', 'backend_url': '', 'api_username': '', 'api_password': ''})
        return config
