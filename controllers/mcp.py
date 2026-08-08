import json
import logging
import time

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

TOOLS = [
    {
        "name": "get_groups",
        "description": "Lấy danh sách khu vực (groups) trong hệ thống PhotoApp.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "description": "Số trang (mặc định 1)"},
                "page_size": {"type": "integer", "description": "Số bản ghi mỗi trang (mặc định 20)"},
                "s": {"type": "string", "description": "Tìm kiếm theo tên hoặc địa chỉ"},
            },
        },
    },
    {
        "name": "get_photo_apps",
        "description": "Lấy danh sách máy chụp ảnh. Có thể lọc theo khu vực.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "description": "Số trang (mặc định 1)"},
                "page_size": {"type": "integer", "description": "Số bản ghi mỗi trang (mặc định 20)"},
                "s": {"type": "string", "description": "Tìm kiếm theo tên hoặc mã máy"},
                "group_ids": {"type": "array", "items": {"type": "integer"}, "description": "Lọc theo ID khu vực"},
            },
        },
    },
    {
        "name": "get_apps_status",
        "description": "Lấy trạng thái thực tế của các máy chụp ảnh (online/offline, giấy còn lại...).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "description": "Số trang (mặc định 1)"},
                "page_size": {"type": "integer", "description": "Số bản ghi mỗi trang (mặc định 20)"},
                "s": {"type": "string", "description": "Tìm kiếm theo tên hoặc mã máy"},
                "group_ids": {"type": "array", "items": {"type": "integer"}, "description": "Lọc theo ID khu vực"},
            },
        },
    },
    {
        "name": "get_statistics",
        "description": "Lấy thống kê doanh thu tổng hợp theo khoảng thời gian.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "Ngày bắt đầu (YYYY-MM-DD)"},
                "end_date": {"type": "string", "description": "Ngày kết thúc (YYYY-MM-DD)"},
                "group_ids": {"type": "array", "items": {"type": "integer"}, "description": "Lọc theo ID khu vực"},
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "get_group_statistics",
        "description": "Lấy thống kê doanh thu chi tiết theo từng khu vực và từng máy.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "Ngày bắt đầu (YYYY-MM-DD)"},
                "end_date": {"type": "string", "description": "Ngày kết thúc (YYYY-MM-DD)"},
                "group_ids": {"type": "array", "items": {"type": "integer"}, "description": "Lọc theo ID khu vực"},
                "page": {"type": "integer", "description": "Số trang (mặc định 1)"},
                "page_size": {"type": "integer", "description": "Số bản ghi mỗi trang (mặc định 20)"},
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "get_transactions",
        "description": "Lấy danh sách giao dịch. Có thể lọc theo ngày, khu vực, máy, kênh thanh toán.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "Ngày bắt đầu (YYYY-MM-DD)"},
                "end_date": {"type": "string", "description": "Ngày kết thúc (YYYY-MM-DD)"},
                "group_ids": {"type": "array", "items": {"type": "integer"}, "description": "Lọc theo ID khu vực"},
                "page": {"type": "integer", "description": "Số trang (mặc định 1)"},
                "page_size": {"type": "integer", "description": "Số bản ghi mỗi trang (mặc định 20)"},
            },
        },
    },
]


def _cors_headers():
    return [
        ('Access-Control-Allow-Origin', '*'),
        ('Access-Control-Allow-Methods', 'GET, POST, OPTIONS'),
        ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
    ]


def _json(data, status=200):
    return request.make_json_response(data, status=status, headers=_cors_headers())


def _get_token():
    auth = request.httprequest.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        return auth[7:].strip()
    return request.httprequest.args.get('token', '').strip()


def _authenticate():
    token_str = _get_token()
    if not token_str:
        return False, None
    token = request.env['isd.mcp.photoapp.token'].sudo().search([
        ('token', '=', token_str),
        ('is_active', '=', True),
        ('expires_date', '>=', fields.Date.today()),
    ], limit=1)
    if not token:
        return False, None
    return True, token


def _execute_tool(config, name, arguments):
    params = dict(arguments)
    params.setdefault('page', 1)
    params.setdefault('page_size', 20)

    endpoint_map = {
        'get_groups': '/api/v1/groups/',
        'get_photo_apps': '/api/v1/photo_apps/',
        'get_apps_status': '/api/v1/apps_status/',
        'get_statistics': '/api/v1/statistics/',
        'get_group_statistics': '/api/v1/group_statistics/',
        'get_transactions': '/api/v1/transactions/',
    }

    endpoint = endpoint_map.get(name)
    if not endpoint:
        return {'error': f'Tool "{name}" không tồn tại'}

    # group_ids cần flatten thành multi-value params
    group_ids = params.pop('group_ids', None)
    result = config._api_get(endpoint, params=params)

    # Nếu cần truyền group_ids thì gọi lại với params đúng
    if group_ids:
        import requests as req
        url = f"{config.backend_url.rstrip('/')}{endpoint}"
        query_params = list(params.items())
        for gid in group_ids:
            query_params.append(('group_ids', gid))
        headers = config._get_headers()
        resp = req.get(url, headers=headers, params=query_params, timeout=30)
        resp.raise_for_status()
        result = resp.json()

    return result


class McpPhotoappController(http.Controller):

    @http.route(
        ['/mcp/photoapp/sse', '/mcp/photoapp/message'],
        type='http', auth='public', methods=['OPTIONS'], csrf=False
    )
    def options(self, **kwargs):
        return request.make_response('', headers=_cors_headers())

    @http.route('/mcp/photoapp/sse', type='http', auth='public', methods=['GET', 'POST'], csrf=False)
    def sse(self, **kwargs):
        if request.httprequest.method == 'POST':
            return self.message(**kwargs)

        ok, _ = _authenticate()
        if not ok:
            return request.make_response('Unauthorized', status=401, headers=_cors_headers())

        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        token = _get_token()
        message_url = f"{base_url}/mcp/photoapp/message?token={token}"

        body = f"event: endpoint\ndata: {message_url}\n\n"
        headers = _cors_headers() + [
            ('Content-Type', 'text/event-stream'),
            ('Cache-Control', 'no-cache'),
            ('X-Accel-Buffering', 'no'),
        ]
        resp = request.make_response(body, headers=headers)
        resp.headers.remove('Content-Length')
        return resp

    @http.route('/mcp/photoapp/message', type='http', auth='public', methods=['POST'], csrf=False)
    def message(self, **kwargs):
        ok, token_rec = _authenticate()
        if not ok:
            return _json({'jsonrpc': '2.0', 'error': {'code': 401, 'message': 'Unauthorized'}}, 401)

        try:
            body = json.loads(request.httprequest.data.decode('utf-8'))
        except Exception:
            return _json({'jsonrpc': '2.0', 'error': {'code': -32700, 'message': 'Parse error'}})

        rpc_id = body.get('id')
        method = body.get('method', '')
        params = body.get('params', {})

        if method == 'initialize':
            return _json({
                'jsonrpc': '2.0', 'id': rpc_id,
                'result': {
                    'protocolVersion': '2024-11-05',
                    'capabilities': {'tools': {}},
                    'serverInfo': {'name': 'isd-mcp-photoapp', 'version': '1.0.0'},
                }
            })

        elif method == 'notifications/initialized':
            return _json({'jsonrpc': '2.0', 'id': rpc_id, 'result': {}})

        elif method == 'tools/list':
            return _json({
                'jsonrpc': '2.0', 'id': rpc_id,
                'result': {'tools': TOOLS}
            })

        elif method == 'tools/call':
            tool_name = params.get('name', '')
            arguments = params.get('arguments', {})

            config = request.env['isd.mcp.photoapp.config'].sudo().search([], limit=1)
            if not config:
                return _json({
                    'jsonrpc': '2.0', 'id': rpc_id,
                    'error': {'code': -32603, 'message': 'Chưa cấu hình PhotoApp backend'}
                })

            t0 = time.time()
            try:
                result = _execute_tool(config, tool_name, arguments)
                _logger.info("MCP PhotoApp tool_call: %s (%.0fms)", tool_name, (time.time() - t0) * 1000)
                return _json({
                    'jsonrpc': '2.0', 'id': rpc_id,
                    'result': {
                        'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False, default=str)}]
                    }
                })
            except Exception as e:
                _logger.exception("MCP PhotoApp tool error: %s", tool_name)
                return _json({
                    'jsonrpc': '2.0', 'id': rpc_id,
                    'error': {'code': -32603, 'message': str(e)}
                })

        else:
            return _json({
                'jsonrpc': '2.0', 'id': rpc_id,
                'error': {'code': -32601, 'message': f'Method "{method}" not supported'}
            })

    @http.route('/mcp/photoapp', type='http', auth='public', methods=['GET', 'POST', 'OPTIONS', 'DELETE'], csrf=False)
    def streamable(self, **kwargs):
        """Streamable HTTP transport — Anthropic API dùng endpoint này."""
        if request.httprequest.method == 'OPTIONS':
            return request.make_response('', headers=_cors_headers())

        if request.httprequest.method == 'GET':
            ok, _ = _authenticate()
            if not ok:
                return request.make_response('Unauthorized', status=401, headers=_cors_headers())
            return request.make_response('OK', headers=_cors_headers())

        if request.httprequest.method == 'DELETE':
            return request.make_response('', status=200, headers=_cors_headers())

        # POST — handle MCP JSON-RPC (same as /message)
        return self.message(**kwargs)
