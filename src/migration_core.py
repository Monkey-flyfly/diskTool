#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
磁盘文件夹迁移工具 - 公共核心模块
包含路径验证、迁移逻辑、日志管理等共享功能
"""

import os
import shutil
import ctypes
import threading
import socket
import logging
import webbrowser
import time

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('migration.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 线程锁，保护共享状态
_lock = threading.Lock()

# 全局日志存储
migration_logs = []

# 全局状态
migration_status = {
    'is_working': False,
    'last_result': None
}

# 全局进度状态
migration_progress = {
    'percent': 0,
    'current_file': '',
    'copied_bytes': 0,
    'total_bytes': 0,
    'phase': ''  # 'copying', 'linking', 'done'
}


def is_admin():
    """检查是否以管理员身份运行"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except (AttributeError, OSError):
        return False


def find_available_port(start_port=8080, max_port=9000):
    """查找可用端口"""
    for port in range(start_port, max_port):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('127.0.0.1', port))
                return port
        except OSError:
            continue
    raise RuntimeError("无法找到可用端口")


def get_folder_size(path):
    """获取文件夹大小"""
    total = 0
    try:
        for dirpath, dirnames, filenames in os.walk(path):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                try:
                    total += os.path.getsize(fp)
                except (OSError, PermissionError):
                    pass
    except Exception:
        pass
    return total


def format_size(size):
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def validate_path(path):
    """验证路径安全性"""
    if not path:
        return False, "路径不能为空"

    # 检查路径遍历
    if '..' in path:
        return False, "路径包含非法字符 '..'"

    # 检查是否为绝对路径
    if not os.path.isabs(path):
        return False, "请输入绝对路径"

    # 检查路径长度 (Windows限制)
    if len(path) > 260:
        return False, "路径过长（超过260字符）"

    # 检查非法字符
    illegal_chars = ['<', '>', '|', '?', '*']
    for char in illegal_chars:
        if char in path:
            return False, f"路径包含非法字符 '{char}'"

    return True, ""


def open_browser_safe(url):
    """安全地打开浏览器"""
    try:
        webbrowser.open(url)
    except Exception as e:
        logger.warning(f"无法自动打开浏览器: {e}")
        print(f"请手动访问: {url}")


def add_log(message, log_type='info'):
    """添加日志（线程安全）"""
    with _lock:
        migration_logs.append({
            'message': message,
            'type': log_type
        })

    # 记录到文件
    if log_type == 'error':
        logger.error(message)
    elif log_type == 'warning':
        logger.warning(message)
    elif log_type == 'success':
        logger.info(f"✅ {message}")
    else:
        logger.info(message)


def clear_logs():
    """清空日志（线程安全）"""
    with _lock:
        migration_logs.clear()


def get_logs():
    """获取日志副本（线程安全）"""
    with _lock:
        return migration_logs.copy()


def get_status():
    """获取状态（线程安全）"""
    with _lock:
        return migration_status.copy()


def set_status(is_working, last_result=None):
    """设置状态（线程安全）"""
    with _lock:
        migration_status['is_working'] = is_working
        migration_status['last_result'] = last_result


def get_progress():
    """获取当前进度（线程安全）"""
    with _lock:
        return migration_progress.copy()


def set_progress(percent, current_file='', phase=''):
    """设置进度（线程安全）"""
    with _lock:
        migration_progress['percent'] = percent
        migration_progress['current_file'] = current_file
        if phase:
            migration_progress['phase'] = phase


def reset_progress():
    """重置进度（线程安全）"""
    with _lock:
        migration_progress['percent'] = 0
        migration_progress['current_file'] = ''
        migration_progress['copied_bytes'] = 0
        migration_progress['total_bytes'] = 0
        migration_progress['phase'] = ''


def copy_folder_with_progress(source, target):
    """带进度回调的文件夹复制

    逐个文件复制，实时更新进度状态
    """
    # 计算总大小
    total_size = get_folder_size(source)
    set_progress(0, '', 'copying')

    copied_size = 0
    file_count = 0

    for dirpath, dirnames, filenames in os.walk(source):
        for filename in filenames:
            src_file = os.path.join(dirpath, filename)
            rel_path = os.path.relpath(src_file, source)
            dst_file = os.path.join(target, rel_path)

            # 创建目标目录
            dst_dir = os.path.dirname(dst_file)
            if not os.path.exists(dst_dir):
                os.makedirs(dst_dir, exist_ok=True)

            # 复制文件（保留元数据）
            shutil.copy2(src_file, dst_file)

            # 更新进度
            try:
                file_size = os.path.getsize(src_file)
                copied_size += file_size
            except (OSError, PermissionError):
                pass

            file_count += 1
            percent = (copied_size / total_size * 100) if total_size > 0 else 100
            set_progress(percent, rel_path, 'copying')

    # 复制完成后删除源文件夹
    shutil.rmtree(source)

    return file_count


def resolve_target(source, target):
    """解析目标路径：如果目标是目录或盘符根，自动补全源文件夹名

    例如:
        resolve_target("C:\\Users\\test", "E:\\")      -> "E:\\test"
        resolve_target("C:\\Users\\test", "E:\\backup") -> "E:\\backup"
        resolve_target("C:\\Users\\test", "E:\\")      -> "E:\\test" (E:\test不存在时)
    """
    if not source or not target:
        return target

    source_name = os.path.basename(os.path.normpath(source))
    target_norm = os.path.normpath(target)

    # 目标是盘符根 (如 "E:\") 或以分隔符结尾 (如 "E:\backup\")
    # 且目标本身不存在 → 自动补全源文件夹名
    if (target.endswith('\\') or target.endswith('/')) and not os.path.exists(target_norm):
        return os.path.join(target_norm, source_name)

    # 目标是一个已存在的目录 → 在其下创建子文件夹
    if os.path.isdir(target_norm):
        return os.path.join(target_norm, source_name)

    return target


def pre_check(source, target):
    """迁移前检查"""
    errors = []

    source_norm = os.path.normpath(source) if source else ""
    target_norm = os.path.normpath(target) if target else ""

    # 检查源路径
    valid, error = validate_path(source)
    if not valid:
        errors.append(f"源路径: {error}")
    elif not os.path.exists(source):
        errors.append("源路径不存在")
    elif not os.path.isdir(source):
        errors.append("源路径不是文件夹")

    # 检查目标路径
    valid, error = validate_path(target)
    if not valid:
        errors.append(f"目标路径: {error}")
    else:
        target_parent = os.path.dirname(target)
        if not target_parent:
            errors.append("目标路径格式无效")
        elif not os.path.exists(target_parent):
            errors.append("目标路径的父目录不存在")

    # 检查是否相同
    if source and target and os.path.exists(source):
        if source_norm == target_norm:
            errors.append("源路径和目标路径相同")

    # 检查目标是否已存在
    if target and os.path.exists(target):
        errors.append("目标路径已存在同名文件夹")

    # 检查权限
    if source and os.path.exists(source):
        if not os.access(source, os.R_OK):
            errors.append("源路径没有读取权限")
        if not os.access(os.path.dirname(source), os.W_OK):
            errors.append("源路径的父目录没有写入权限（用于删除原文件夹）")

    if target and os.path.dirname(target) and os.path.exists(os.path.dirname(target)):
        if not os.access(os.path.dirname(target), os.W_OK):
            errors.append("目标路径的父目录没有写入权限")

    # 检查是否在同一个驱动器
    if source and target and os.path.exists(source):
        source_drive = os.path.splitdrive(os.path.abspath(source))[0]
        target_drive = os.path.splitdrive(os.path.abspath(target))[0]
        if source_drive == target_drive:
            errors.append("源路径和目标路径在同一个驱动器，无需迁移")

    return errors


def migrate_folders(source, target):
    """执行迁移"""
    try:
        set_status(is_working=True)
        reset_progress()
        clear_logs()

        add_log("=" * 50)
        add_log("开始迁移前检查...")
        add_log("=" * 50)

        # 执行检查
        errors = pre_check(source, target)
        if errors:
            add_log("\n❌ 迁移前检查失败：", 'error')
            for error in errors:
                add_log(f"  • {error}", 'error')
            add_log("\n请修正上述问题后重试", 'error')
            set_status(is_working=False, last_result=False)
            reset_progress()
            return False

        add_log("✅ 迁移前检查通过", 'success')

        # 获取文件夹信息
        add_log("\n" + "=" * 50)
        add_log("文件夹信息：")
        add_log("=" * 50)
        folder_size = get_folder_size(source)
        add_log(f"  源路径：{source}")
        add_log(f"  目标路径：{target}")
        add_log(f"  文件夹大小：{format_size(folder_size)}")

        # 复制文件夹（带进度）
        add_log("\n" + "=" * 50)
        add_log("开始复制文件夹...")
        add_log("=" * 50)

        try:
            # 确保目标父目录存在
            target_parent = os.path.dirname(target)
            if not os.path.exists(target_parent):
                os.makedirs(target_parent, exist_ok=True)

            file_count = copy_folder_with_progress(source, target)
            add_log(f"✅ 文件夹复制成功，共 {file_count} 个文件", 'success')
        except Exception as e:
            add_log(f"❌ 文件夹复制失败：{str(e)}", 'error')
            set_status(is_working=False, last_result=False)
            reset_progress()
            return False

        # 创建符号链接
        add_log("\n开始创建符号链接...")
        set_progress(100, '', 'linking')

        try:
            os.symlink(target, source)
            add_log("✅ 符号链接创建成功", 'success')
        except OSError as e:
            # 符号链接失败，自动回滚：将文件夹移回原位置
            add_log(f"❌ 创建符号链接失败：{str(e)}", 'error')

            if "privilege" in str(e).lower() or "权限" in str(e):
                add_log("原因：需要管理员权限", 'error')
            else:
                add_log(f"错误详情：{str(e)}", 'error')

            add_log("\n🔄 正在自动回滚：将文件夹移回原位置...", 'warning')
            try:
                shutil.move(target, source)
                add_log("✅ 回滚成功：文件夹已移回原位置", 'success')
            except Exception as rollback_error:
                add_log(f"❌ 回滚失败：{str(rollback_error)}", 'error')
                add_log(f"\n⚠️ 请手动恢复：move \"{target}\" \"{source}\"", 'warning')

            add_log("\n请以管理员身份重新运行工具后重试", 'info')
            set_status(is_working=False, last_result=False)
            reset_progress()
            return False

        # 完成
        add_log("\n" + "=" * 50)
        add_log("🎉 迁移完成！", 'success')
        add_log("=" * 50)
        add_log(f"源文件夹：{source}")
        add_log(f"实际位置：{target}")
        add_log("符号链接已创建，原路径访问不受影响", 'success')

        set_progress(100, '', 'done')
        set_status(is_working=False, last_result=True)
        return True

    except Exception as e:
        add_log(f"\n❌ 迁移过程中发生错误：{str(e)}", 'error')
        set_status(is_working=False, last_result=False)
        reset_progress()
        return False


def start_migration_thread(source, target):
    """在新线程中启动迁移"""
    # 自动补全目标路径
    target = resolve_target(source, target)

    def run():
        migrate_folders(source, target)
    thread = threading.Thread(target=run)
    thread.daemon = True
    thread.start()
    # 等待一小段时间，让日志开始产生
    time.sleep(0.5)
    return get_logs()
