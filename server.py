#!/usr/bin/env python3
"""
Multithreaded HTTP File Server with Counter and Rate Limiting - FIXED VERSION
"""

import socket
import sys
import os
import threading
from pathlib import Path
from urllib.parse import unquote
import mimetypes
from datetime import datetime
import time
from collections import defaultdict
from threading import Lock

# Initialize mimetypes
mimetypes.init()

# Global variables for counters and rate limiting
request_counters = defaultdict(int)
counter_lock = Lock()
request_timestamps = defaultdict(list)
rate_limit_lock = Lock()

# Configuration
RATE_LIMIT_REQUESTS = 5  # 5 requests
RATE_LIMIT_WINDOW = 1    # per second
SIMULATED_DELAY = 1.0    # 1 second delay for testing

def parse_request(request_data):
    """Parse HTTP request and return method, path, and headers."""
    lines = request_data.split('\r\n')
    request_line = lines[0]
    parts = request_line.split()
    
    if len(parts) < 2:
        return None, None, {}
    
    method = parts[0]
    path = parts[1]
    
    # Parse headers
    headers = {}
    for line in lines[1:]:
        if ':' in line:
            key, value = line.split(':', 1)
            headers[key.strip().lower()] = value.strip()
    
    return method, path, headers

def get_content_type(file_path):
    """Determine content type based on file extension."""
    extension = file_path.suffix.lower()
    content_types = {
        '.html': 'text/html',
        '.htm': 'text/html',
        '.pdf': 'application/pdf',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
        '.txt': 'text/plain',
        '.css': 'text/css',
        '.js': 'application/javascript',
    }
    return content_types.get(extension, 'application/octet-stream')

def check_rate_limit(client_ip):
    """Check if client has exceeded rate limit - FIXED VERSION."""
    current_time = time.time()
    
    with rate_limit_lock:
        # Clean old timestamps (older than 1 second)
        request_timestamps[client_ip] = [
            ts for ts in request_timestamps[client_ip] 
            if current_time - ts < RATE_LIMIT_WINDOW
        ]
        
        # Check if limit exceeded
        if len(request_timestamps[client_ip]) >= RATE_LIMIT_REQUESTS:
            return False
        
        # Add current timestamp
        request_timestamps[client_ip].append(current_time)
        return True

def update_request_counter(file_path):
    """Update request counter for a file - FIXED to only count successful file requests."""
    with counter_lock:#delete this line if you want to get a naive implementation that shows there is a race condition 
        request_counters[file_path] += 1
        print(f"DEBUG: Counter for {os.path.basename(file_path)} is now {request_counters[file_path]}")
    return request_counters[file_path]

def generate_directory_listing(dir_path, url_path):
    """Generate a clean HTML page showing directory contents with request counters."""
    try:
        items = sorted(os.listdir(dir_path))
    except PermissionError:
        return None
    
    # Get directory info
    dir_name = os.path.basename(dir_path) if url_path != '/' else 'Root Directory'
    item_count = len(items)
    
    # Start HTML with simple, clean styling
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Directory: {url_path}</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: white;
            color: #333;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        .header {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 5px;
            margin-bottom: 20px;
            border-left: 4px solid #007acc;
        }}
        .header h1 {{
            margin: 0 0 10px 0;
            color: #333;
        }}
        .path {{
            color: #666;
            font-family: monospace;
            background: #fff;
            padding: 5px 10px;
            border-radius: 3px;
            border: 1px solid #ddd;
        }}
        .file-list {{
            background: white;
            border: 1px solid #ddd;
            border-radius: 5px;
            overflow: hidden;
        }}
        .list-header {{
            background: #f8f9fa;
            padding: 15px 20px;
            border-bottom: 1px solid #ddd;
            font-weight: bold;
            color: #555;
            display: flex;
        }}
        .file-item {{
            display: flex;
            align-items: center;
            padding: 12px 20px;
            border-bottom: 1px solid #f0f0f0;
            text-decoration: none;
            color: #333;
        }}
        .file-item:hover {{
            background-color: #f8f9fa;
        }}
        .file-item:last-child {{
            border-bottom: none;
        }}
        .file-icon {{
            margin-right: 12px;
            font-size: 18px;
            width: 24px;
            text-align: center;
        }}
        .file-name {{
            flex: 2;
            font-weight: 500;
        }}
        .file-size {{
            color: #666;
            font-size: 14px;
            flex: 1;
            text-align: right;
            margin-right: 20px;
        }}
        .file-count {{
            color: #007acc;
            font-size: 14px;
            font-weight: bold;
            flex: 0.5;
            text-align: center;
            background: #e3f2fd;
            padding: 2px 8px;
            border-radius: 12px;
        }}
        .file-date {{
            color: #888;
            font-size: 14px;
            flex: 1;
            text-align: right;
        }}
        .dir-item {{
            background-color: #f0f7ff;
        }}
        .dir-item:hover {{
            background-color: #e6f3ff;
        }}
        .breadcrumb {{
            margin-bottom: 15px;
            font-size: 14px;
        }}
        .breadcrumb a {{
            color: #007acc;
            text-decoration: none;
        }}
        .breadcrumb a:hover {{
            text-decoration: underline;
        }}
        .stats {{
            color: #666;
            font-size: 14px;
            margin-top: 10px;
        }}
        .rate-limit-info {{
            background: #fff3cd;
            border: 1px solid #ffeaa7;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 15px;
            font-size: 14px;
        }}
        .rate-limited {{
            background: #f8d7da;
            border: 1px solid #f5c6cb;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 15px;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📁 {dir_name}</h1>
            <div class="path">/{url_path}</div>
            <div class="stats">{item_count} items | Rate Limit: {RATE_LIMIT_REQUESTS} req/sec</div>
        </div>
        
        <div class="rate-limit-info">
            <strong>Rate Limiting Active:</strong> {RATE_LIMIT_REQUESTS} requests per second per client IP
        </div>
"""
    
    # Add breadcrumb navigation
    if url_path != '/':
        parts = url_path.rstrip('/').split('/')
        breadcrumb = []
        current_path = ''
        for part in parts:
            current_path += part + '/'
            breadcrumb.append(f'<a href="{current_path}">{part}</a>')
        html += ' / '.join(['<a href="/">root</a>'] + breadcrumb)
    else:
        html += '<a href="/">root</a>'
    
    html += """
        </div>
        
        <div class="file-list">
            <div class="list-header">
                <span class="file-name">Name</span>
                <span class="file-size">Size</span>
                <span class="file-count">Requests</span>
                <span class="file-date">Modified</span>
            </div>
"""
    
    # Add parent directory link if not root
    if url_path != '/':
        parent_path = '/'.join(url_path.rstrip('/').split('/')[:-1]) or '/'
        html += f"""
            <a href="{parent_path}" class="file-item dir-item">
                <div class="file-icon">📁</div>
                <div class="file-name">.. (Parent Directory)</div>
                <div class="file-size"></div>
                <div class="file-count"></div>
                <div class="file-date"></div>
            </a>
"""
    
    # List directories first, then files
    dirs = []
    files = []
    
    for item in items:
        if item.startswith('.'):
            continue
            
        item_path = os.path.join(dir_path, item)
        if os.path.isdir(item_path):
            dirs.append(item)
        else:
            files.append(item)
    
    # Add directories
    for item in dirs:
        item_path = os.path.join(dir_path, item)
        link_path = url_path.rstrip('/') + '/' + item
        stat = os.stat(item_path)
        date_modified = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M')
        
        html += f"""
            <a href="{link_path}" class="file-item dir-item">
                <div class="file-icon">📁</div>
                <div class="file-name">{item}/</div>
                <div class="file-size"></div>
                <div class="file-count"></div>
                <div class="file-date">{date_modified}</div>
            </a>
"""
    
    # Add files
    for item in files:
        item_path = os.path.join(dir_path, item)
        link_path = url_path.rstrip('/') + '/' + item
        stat = os.stat(item_path)
        size = format_file_size(stat.st_size)
        date_modified = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M')
        
        # Get request count
        count = request_counters.get(item_path, 0)
        
        # Choose icon based on file type
        icon = get_file_icon(item)
        
        html += f"""
            <a href="{link_path}" class="file-item">
                <div class="file-icon">{icon}</div>
                <div class="file-name">{item}</div>
                <div class="file-size">{size}</div>
                <div class="file-count">{count}</div>
                <div class="file-date">{date_modified}</div>
            </a>
"""
    
    html += """
        </div>
    </div>
</body>
</html>"""
    
    return html

def get_file_icon(filename):
    """Return appropriate icon for file type."""
    ext = os.path.splitext(filename)[1].lower()
    icons = {
        '.pdf': '📄',
        '.html': '🌐',
        '.htm': '🌐',
        '.png': '🖼️',
        '.jpg': '🖼️',
        '.jpeg': '🖼️',
        '.gif': '🖼️',
        '.txt': '📝',
        '.zip': '📦',
        '.mp4': '🎬',
        '.mp3': '🎵',
    }
    return icons.get(ext, '📄')

def format_file_size(size_bytes):
    """Format file size in human-readable format."""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"

def create_response(status_code, status_text, content_type, body, is_binary=False):
    """Create an HTTP response."""
    response = f"HTTP/1.1 {status_code} {status_text}\r\n"
    response += f"Content-Type: {content_type}\r\n"
    response += f"Content-Length: {len(body)}\r\n"
    response += "Connection: close\r\n"
    response += "\r\n"
    
    if is_binary:
        return response.encode('utf-8') + body
    else:
        return (response + body).encode('utf-8')

def handle_request(request_data, base_dir, client_address):
    """Process HTTP request and return response - FIXED VERSION."""
    method, url_path, headers = parse_request(request_data)
    
    if method is None:
        return create_response(400, "Bad Request", "text/html", 
                             "<html><body><h1>400 Bad Request</h1></body></html>")
    
    if method != "GET":
        return create_response(405, "Method Not Allowed", "text/html",
                             "<html><body><h1>405 Method Not Allowed</h1></body></html>")
    
    # Check rate limiting FIRST
    client_ip = client_address[0]
    if not check_rate_limit(client_ip):
        print(f"RATE LIMIT HIT for {client_ip}")
        return create_response(429, "Too Many Requests", "text/html",
                             f"<html><body><h1>429 Too Many Requests</h1><p>Rate limit exceeded: {RATE_LIMIT_REQUESTS} requests per second</p></body></html>")
    
    # Decode and sanitize path
    url_path = unquote(url_path)
    
    # Remove leading slash and prevent directory traversal
    if url_path.startswith('/'):
        url_path = url_path[1:]
    
    # Prevent directory traversal attacks
    if '..' in url_path:
        return create_response(403, "Forbidden", "text/html",
                             "<html><body><h1>403 Forbidden - Directory traversal not allowed</h1></body></html>")
    
    # Construct full file path
    file_path = Path(base_dir) / url_path
    
    try:
        # Resolve to absolute path and ensure it's within base_dir
        file_path = file_path.resolve()
        base_dir_resolved = Path(base_dir).resolve()
        
        if not str(file_path).startswith(str(base_dir_resolved)):
            return create_response(403, "Forbidden", "text/html",
                                 "<html><body><h1>403 Forbidden - Access outside base directory</h1></body></html>")
        
        # Check if path exists
        if not file_path.exists():
            return create_response(404, "Not Found", "text/html",
                                 f"<html><body><h1>404 Not Found</h1><p>File not found: {url_path}</p></body></html>")
        
        # Handle directory
        if file_path.is_dir():
            # Generate directory listing (ignore index.html)
            listing_html = generate_directory_listing(file_path, url_path or '/')
            if listing_html is None:
                return create_response(403, "Forbidden", "text/html",
                                     "<html><body><h1>403 Forbidden - Cannot read directory</h1></body></html>")
            return create_response(200, "OK", "text/html", listing_html)
        
        # Simulate work delay for testing (only for actual files, not directories)
        time.sleep(SIMULATED_DELAY)
        
        # Update request counter (only for successful file requests)
        update_request_counter(str(file_path))
        
        # Read and serve file
        content_type = get_content_type(file_path)
        
        # Read file based on type
        if content_type.startswith('image/') or content_type in ['application/pdf', 'application/octet-stream']:
            with open(file_path, 'rb') as f:
                body = f.read()
            return create_response(200, "OK", content_type, body, is_binary=True)
        else:
            with open(file_path, 'r', encoding='utf-8') as f:
                body = f.read()
            return create_response(200, "OK", content_type, body)
    
    except PermissionError:
        return create_response(403, "Forbidden", "text/html",
                             "<html><body><h1>403 Forbidden - Permission denied</h1></body></html>")
    except Exception as e:
        print(f"Error: {e}")
        return create_response(500, "Internal Server Error", "text/html",
                             f"<html><body><h1>500 Internal Server Error</h1><p>{str(e)}</p></body></html>")

def handle_client_connection(client_socket, client_address, base_dir):
    """Handle a single client connection in a separate thread."""
    try:
        # Receive request
        request_data = client_socket.recv(4096).decode('utf-8')
        
        if request_data:
            # Parse and log request
            lines = request_data.split('\r\n')
            if lines and lines[0]:
                print(f"{datetime.now().strftime('%H:%M:%S')} - {client_address[0]} - {lines[0]}")
            
            # Handle request
            response = handle_request(request_data, base_dir, client_address)
            
            # Send response
            client_socket.sendall(response)
    
    except Exception as e:
        print(f"Error handling request from {client_address}: {e}")
    
    finally:
        client_socket.close()

def start_server(directory, host='0.0.0.0', port=8080):
    """Start the multithreaded HTTP server."""
    # Verify directory exists
    if not os.path.isdir(directory):
        print(f"Error: Directory '{directory}' does not exist.", flush=True)
        sys.exit(1)
    
    # Create socket
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_socket.bind((host, port))
        server_socket.listen(10)  # Increased backlog for multiple connections
        print(f"Multithreaded Server started on http://{host}:{port}/", flush=True)
        print(f"Serving files from: {os.path.abspath(directory)}", flush=True)
        print(f"Rate limiting: {RATE_LIMIT_REQUESTS} requests per second per IP", flush=True)
        print(f"Simulated delay: {SIMULATED_DELAY} seconds", flush=True)
        print("Press Ctrl+C to stop the server.", flush=True)
        print("-" * 50, flush=True)
        
        while True:
            # Accept connection
            client_socket, client_address = server_socket.accept()
            
            # Create a new thread for each client
            client_thread = threading.Thread(
                target=handle_client_connection,
                args=(client_socket, client_address, directory)
            )
            # Handle request in main thread (no threading)
           # handle_client_connection(client_socket, client_address, directory)
            client_thread.daemon = True
            client_thread.start()
            
            print(f"Active threads: {threading.active_count() - 1}", flush=True)
    
    except KeyboardInterrupt:
        print("\n\nShutting down server...")
    except Exception as e:
        print(f"Server error: {e}")
    finally:
        server_socket.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python server.py <directory> [port]")
        print("Example: python server.py ./content 8080")
        print("Example: python server.py /path/to/your/pdf/folder 8000")
        sys.exit(1)
    
    directory = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
    
    start_server(directory, port=port)