import logging
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class IsdMcpSyncWizard(models.TransientModel):
    _name = 'isd.mcp.sync.wizard'
    _description = 'Đồng bộ dữ liệu từ PhotoApp'

    sync_groups = fields.Boolean(string='Đồng bộ Khu vực', default=True)
    sync_photo_apps = fields.Boolean(string='Đồng bộ Máy chụp ảnh', default=True)
    sync_transactions = fields.Boolean(string='Đồng bộ Giao dịch', default=False)
    date_from = fields.Date(string='Từ ngày')
    date_to = fields.Date(string='Đến ngày')
    result_message = fields.Text(string='Kết quả', readonly=True)
    state = fields.Selection([
        ('draft', 'Chưa đồng bộ'),
        ('done', 'Hoàn thành'),
    ], default='draft')

    def action_sync(self):
        self.ensure_one()
        config = self.env['isd.mcp.photoapp.config'].get_config()
        messages = []

        if self.sync_groups:
            count = self._sync_groups(config)
            messages.append(f'Khu vực: đồng bộ {count} bản ghi')

        if self.sync_photo_apps:
            count = self._sync_photo_apps(config)
            messages.append(f'Máy chụp ảnh: đồng bộ {count} bản ghi')

        if self.sync_transactions:
            if not self.date_from or not self.date_to:
                raise UserError('Vui lòng chọn khoảng thời gian để đồng bộ giao dịch.')
            count = self._sync_transactions(config)
            messages.append(f'Giao dịch: đồng bộ {count} bản ghi')

        self.write({
            'result_message': '\n'.join(messages),
            'state': 'done',
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _sync_groups(self, config):
        items = config._api_get_all('/api/v1/groups/')
        Group = self.env['isd.mcp.group']
        count = 0
        for item in items:
            existing = Group.search([('external_id', '=', item['id'])], limit=1)
            vals = {
                'external_id': item['id'],
                'name': item.get('name', ''),
                'address': item.get('address', ''),
            }
            if existing:
                existing.write(vals)
            else:
                Group.create(vals)
            count += 1
        return count

    def _sync_photo_apps(self, config):
        items = config._api_get_all('/api/v1/photo_apps/')
        PhotoApp = self.env['isd.mcp.photo.app']
        Group = self.env['isd.mcp.group']
        count = 0
        now = fields.Datetime.now()
        for item in items:
            group_id = False
            group_data = item.get('group')
            if group_data and group_data.get('id'):
                group = Group.search([('external_id', '=', group_data['id'])], limit=1)
                if group:
                    group_id = group.id

            vals = {
                'external_id': item['id'],
                'name': item.get('name', ''),
                'code': item.get('code', ''),
                'status': item.get('status', False),
                'group_id': group_id,
                'max_prints': item.get('max_prints', 0),
                'printer_paper_count': item.get('printer_paper_count', 0),
                'last_synced': now,
            }
            existing = PhotoApp.search([('external_id', '=', item['id'])], limit=1)
            if existing:
                existing.write(vals)
            else:
                PhotoApp.create(vals)
            count += 1
        return count

    def _sync_transactions(self, config):
        Transaction = self.env['isd.mcp.transaction']
        PhotoApp = self.env['isd.mcp.photo.app']
        params = {
            'start_date': str(self.date_from),
            'end_date': str(self.date_to),
        }
        items = config._api_get_all('/api/v1/transactions/', extra_params=params)
        count = 0
        for item in items:
            photo_app_id = False
            photo_app_data = item.get('photo_app')
            if photo_app_data and photo_app_data.get('id'):
                pa = PhotoApp.search([('external_id', '=', photo_app_data['id'])], limit=1)
                if pa:
                    photo_app_id = pa.id

            vals = {
                'external_id': item['id'],
                'photo_app_id': photo_app_id,
                'date': item.get('date'),
                'price': item.get('price', 0),
                'real_price': item.get('real_price', 0),
                'quantity': item.get('quantity', 0),
                'status': item.get('status', False),
                'payment_provider': item.get('payment_provider', False),
                'promotion_code': item.get('promo_code_value', ''),
            }
            existing = Transaction.search([('external_id', '=', item['id'])], limit=1)
            if existing:
                existing.write(vals)
            else:
                Transaction.create(vals)
            count += 1
        return count
