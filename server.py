import json
import sqlite3
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timezone, timedelta

# 定义北京时间时区 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))

# 数据库初始化
def init_db():
    conn = sqlite3.connect('data.db')
    cursor = conn.cursor()
    # 创建访问次数表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS visits (
            uid TEXT PRIMARY KEY,
            count INTEGER DEFAULT 0
        )
    ''')
    # 创建留言表
    # 注意：这里去掉了 DEFAULT CURRENT_TIMESTAMP，改为在 Python 中生成北京时间
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT,
            content TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

class RequestHandler(BaseHTTPRequestHandler):
    # 统一返回 JSON 格式
    def send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    # 处理 GET 请求
    def do_GET(self):
        # 解析 URL 路径和参数
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path
        query_params = urllib.parse.parse_qs(parsed_path.query)
        
        # 提取路径中的 uid (例如 /inc/123 -> 123)
        parts = path.strip('/').split('/')
        if len(parts) < 2:
            self.send_json(404, {"error": "接口不存在"})
            return

        action, uid = parts[0], parts[1]

        conn = sqlite3.connect('data.db')
        cursor = conn.cursor()

        try:
            # 1. 用户被访问数增加1次
            if action == 'inc':
                cursor.execute("INSERT INTO visits (uid, count) VALUES (?, 1) ON CONFLICT(uid) DO UPDATE SET count = count + 1", (uid,))
                conn.commit()
                self.send_json(200, {"success": True})

            # 2. 返回用户被访问数 (只返回数字)
            elif action == 'sum':
                cursor.execute("SELECT count FROM visits WHERE uid = ?", (uid,))
                row = cursor.fetchone()
                count = row[0] if row else 0 
                self.send_json(200, {"visit_count": count})

            # 3. 插入一条用户的留言
            elif action == 'rec':
                if 'mes' in query_params:
                    message = query_params['mes'][0]
                    # 获取当前的北京时间，并格式化为字符串
                    beijing_now = datetime.now(BEIJING_TZ).strftime('%Y-%m-%d %H:%M:%S')
                    cursor.execute("INSERT INTO messages (uid, content, timestamp) VALUES (?, ?, ?)", (uid, message, beijing_now))
                    conn.commit()
                    self.send_json(200, {"success": True})
                else:
                    self.send_json(400, {"success": False, "error": "缺少 mes 参数"})

            # 4. 返回用户全部留言 (按时间倒序)
            elif action == 'qry':
                cursor.execute("SELECT content, timestamp FROM messages WHERE uid = ? ORDER BY timestamp DESC", (uid,))
                # 组装成包含日期和内容的 JSON 数组
                messages = [{"time": row[1], "content": row[0]} for row in cursor.fetchall()]
                self.send_json(200, messages)
            
            else:
                self.send_json(404, {"error": "未知操作"})

        except Exception as e:
            self.send_json(500, {"success": False, "error": str(e)})
        finally:
            conn.close()

if __name__ == '__main__':
    init_db()
    # 监听所有 IP，端口设为 8000
    server_address = ('0.0.0.0', 8000)
    httpd = HTTPServer(server_address, RequestHandler)
    print("服务已启动，访问地址: http://0.0.0.0:8000")
    httpd.serve_forever()