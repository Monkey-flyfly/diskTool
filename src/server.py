#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
磁盘文件夹迁移工具 - Web服务器
用法:
    python server.py              # 基础版
    python server.py --enhanced   # 增强版
"""

import os
import sys
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

from migration_core import (
    is_admin, find_available_port, open_browser_safe,
    get_status, get_logs, get_progress, resolve_target, start_migration_thread
)

# 是否为增强版
ENHANCED = '--enhanced' in sys.argv


class RequestHandler(BaseHTTPRequestHandler):
    """HTTP请求处理器"""

    def log_message(self, format, *args):
        """禁用默认日志"""
        pass

    def send_json_response(self, data, status_code=200):
        """发送JSON响应"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        """处理CORS预检请求"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        """处理GET请求"""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parsed.query

        if path == '/' or path == '/index.html':
            self.serve_html()
        elif path == '/api/status':
            self.handle_status()
        elif path == '/api/logs':
            self.handle_get_logs()
        elif path == '/api/progress':
            self.handle_progress()
        elif path == '/api/resolve':
            self.handle_resolve()
        else:
            self.send_error(404)

    def do_POST(self):
        """处理POST请求"""
        path = urlparse(self.path).path
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)

        try:
            data = json.loads(post_data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            data = {}

        if path == '/api/migrate':
            self.handle_migrate(data)
        else:
            self.send_error(404)

    def serve_html(self):
        """提供HTML页面"""
        try:
            html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html')
            with open(html_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # 增强版注入标识
            if ENHANCED:
                content = content.replace(
                    '<head>',
                    '<head><script>window.__ENHANCED__=true;</script>',
                    1
                )

            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))
        except FileNotFoundError:
            self.send_error(404, 'index.html not found')

    def handle_status(self):
        """处理状态检查"""
        status = get_status()
        response = {
            'status': 'running',
            'is_working': status['is_working'],
            'last_result': status['last_result']
        }
        self.send_json_response(response)

    def handle_get_logs(self):
        """获取最新日志"""
        status = get_status()
        logs = get_logs()
        response = {
            'logs': logs,
            'is_working': status['is_working']
        }
        self.send_json_response(response)

    def handle_progress(self):
        """获取迁移进度"""
        progress = get_progress()
        self.send_json_response(progress)

    def handle_resolve(self):
        """解析目标路径"""
        from urllib.parse import parse_qs
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        source = params.get('source', [''])[0].strip()
        target = params.get('target', [''])[0].strip()

        resolved = resolve_target(source, target)
        self.send_json_response({'resolved': resolved})

    def handle_migrate(self, data):
        """处理迁移请求"""
        source = data.get('source', '').strip()
        target = data.get('target', '').strip()

        if not source or not target:
            response = {
                'success': False,
                'logs': [{'message': '源路径和目标路径不能为空', 'type': 'error'}]
            }
            self.send_json_response(response, 400)
            return

        logs = start_migration_thread(source, target)
        response = {
            'success': True,
            'logs': logs
        }
        self.send_json_response(response)


def main():
    """主函数"""
    mode = "增强版" if ENHANCED else "基础版"

    # 检查管理员权限
    if not is_admin():
        print("=" * 50)
        print("⚠️  此工具需要管理员权限才能创建符号链接")
        print("=" * 50)
        print()
        print("请以管理员身份运行此程序：")
        print("  右键点击命令提示符，选择'以管理员身份运行'")
        print("  然后运行: python server.py")
        print()
        print("或者直接运行 run_as_admin.bat")
        print("=" * 50)

        response = input("\n是否继续运行？（仅查看界面，无法创建链接）[y/N]: ")
        if response.lower() != 'y':
            return

    # 查找可用端口
    try:
        port = find_available_port()
    except RuntimeError as e:
        print(f"错误: {e}")
        return

    host = '127.0.0.1'

    # 创建服务器
    server = HTTPServer((host, port), RequestHandler)

    print("=" * 50)
    print(f"🚀 磁盘文件夹迁移工具 ({mode}) - Web服务器已启动")
    print("=" * 50)
    print()
    print(f"📡 访问地址: http://{host}:{port}")
    print()
    print("使用方法：")
    print("1. 浏览器会自动打开工具界面")
    print("2. 输入或粘贴要迁移的文件夹路径")
    print("3. 点击'开始迁移'")
    print()
    print("⚠️  注意：创建符号链接需要管理员权限")
    print()
    print("按 Ctrl+C 停止服务器")
    print("=" * 50)

    # 自动打开浏览器
    threading.Timer(1.0, open_browser_safe, args=[f'http://{host}:{port}']).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.server_close()


if __name__ == "__main__":
    main()
