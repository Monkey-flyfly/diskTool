#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
磁盘文件夹迁移工具 - tkinter桌面版
用于将文件夹迁移到其他磁盘，并创建符号链接释放空间
"""

import os
import sys
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import ctypes
import threading

from migration_core import (
    is_admin, get_folder_size, format_size, pre_check, resolve_target,
    copy_folder_with_progress, set_progress, reset_progress
)
import logging
logger = logging.getLogger(__name__)


def run_as_admin():
    """以管理员身份重新运行程序"""
    try:
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        sys.exit(0)
    except Exception as e:
        print(f"无法请求管理员权限: {e}")
        sys.exit(1)


class MigrateTool:
    """磁盘文件夹迁移工具主类"""

    def __init__(self, root):
        self.root = root
        self.root.title("磁盘文件夹迁移工具")
        self.root.geometry("650x550")
        self.root.resizable(True, True)

        # 设置最小尺寸
        self.root.minsize(550, 450)

        # 创建变量
        self.source_var = tk.StringVar()
        self.target_var = tk.StringVar()
        self.is_working = False

        # 创建UI
        self.create_widgets()

    def create_widgets(self):
        """创建界面组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = ttk.Label(
            main_frame,
            text="磁盘文件夹迁移工具",
            font=("微软雅黑", 16, "bold")
        )
        title_label.pack(pady=(0, 5))

        # 说明
        desc_label = ttk.Label(
            main_frame,
            text="将文件夹迁移到其他磁盘，通过创建符号链接释放空间",
            foreground="gray"
        )
        desc_label.pack(pady=(0, 15))

        # 源路径
        source_frame = ttk.LabelFrame(main_frame, text="迁移文件夹（源路径）", padding="10")
        source_frame.pack(fill=tk.X, pady=(0, 10))

        source_inner = ttk.Frame(source_frame)
        source_inner.pack(fill=tk.X)

        source_entry = ttk.Entry(source_inner, textvariable=self.source_var)
        source_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        source_btn = ttk.Button(source_inner, text="浏览...", command=self.browse_source)
        source_btn.pack(side=tk.RIGHT)

        # 目标路径
        target_frame = ttk.LabelFrame(main_frame, text="迁移目标路径", padding="10")
        target_frame.pack(fill=tk.X, pady=(0, 15))

        target_inner = ttk.Frame(target_frame)
        target_inner.pack(fill=tk.X)

        target_entry = ttk.Entry(target_inner, textvariable=self.target_var)
        target_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        target_btn = ttk.Button(target_inner, text="浏览...", command=self.browse_target)
        target_btn.pack(side=tk.RIGHT)

        # 按钮框架
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        # 迁移按钮
        self.migrate_btn = ttk.Button(
            btn_frame,
            text="开始迁移",
            command=self.start_migration
        )
        self.migrate_btn.pack(side=tk.LEFT, padx=(0, 10))

        # 清空日志按钮
        clear_btn = ttk.Button(
            btn_frame,
            text="清空日志",
            command=self.clear_log
        )
        clear_btn.pack(side=tk.LEFT)

        # 状态栏
        self.status_var = tk.StringVar(value="就绪")
        status_label = ttk.Label(main_frame, textvariable=self.status_var, foreground="blue")
        status_label.pack(pady=(5, 5))

        # 进度条
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 10))

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            mode='determinate'
        )
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        self.progress_label = ttk.Label(progress_frame, text="0%", width=8)
        self.progress_label.pack(side=tk.RIGHT)

        # 日志区域
        log_frame = ttk.LabelFrame(main_frame, text="日志输出", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)

        # 日志文本框和滚动条
        log_inner = ttk.Frame(log_frame)
        log_inner.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_inner, height=10, wrap=tk.WORD, font=("Consolas", 10))
        scrollbar = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 设置日志文本框为只读
        self.log_text.configure(state=tk.DISABLED)

    def browse_source(self):
        """浏览选择源文件夹"""
        path = filedialog.askdirectory(title="选择要迁移的文件夹")
        if path:
            self.source_var.set(path)

    def browse_target(self):
        """浏览选择目标文件夹"""
        path = filedialog.askdirectory(title="选择迁移目标目录")
        if path:
            # 自动生成目标文件夹名
            source = self.source_var.get()
            if source:
                folder_name = os.path.basename(source)
                target = os.path.join(path, folder_name)
                self.target_var.set(target)
            else:
                self.target_var.set(path)

    def _log_to_ui(self, message):
        """在主线程中更新日志UI（内部方法）"""
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def log(self, message):
        """输出日志（线程安全）"""
        # 调度到主线程执行UI更新
        self.root.after(0, self._log_to_ui, message)
        # 记录到文件
        logger.info(message)

    def _clear_log_ui(self):
        """在主线程中清空日志UI（内部方法）"""
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def clear_log(self):
        """清空日志（线程安全）"""
        self.root.after(0, self._clear_log_ui)

    def _update_status_ui(self, status):
        """在主线程中更新状态UI（内部方法）"""
        self.status_var.set(status)

    def update_status(self, status):
        """更新状态（线程安全）"""
        self.root.after(0, self._update_status_ui, status)

    def _update_progress_ui(self, percent, current_file=''):
        """在主线程中更新进度UI"""
        self.progress_var.set(percent)
        self.progress_label.configure(text=f"{percent:.1f}%")
        if current_file:
            self.status_var.set(f"迁移中: {current_file}")

    def update_progress(self, percent, current_file=''):
        """更新进度（线程安全）"""
        self.root.after(0, self._update_progress_ui, percent, current_file)

    def _reset_progress_ui(self):
        """在主线程中重置进度UI"""
        self.progress_var.set(0)
        self.progress_label.configure(text="0%")

    def reset_progress(self):
        """重置进度（线程安全）"""
        self.root.after(0, self._reset_progress_ui)

    def start_migration(self):
        """开始迁移"""
        if self.is_working:
            messagebox.showwarning("警告", "迁移正在进行中，请等待完成")
            return

        # 获取路径
        source = self.source_var.get().strip()
        target = self.target_var.get().strip()

        # 验证输入
        if not source:
            messagebox.showwarning("警告", "请输入要迁移的文件夹路径（源路径）")
            return

        if not target:
            messagebox.showwarning("警告", "请输入迁移目标路径")
            return

        if source == target:
            messagebox.showwarning("警告", "源路径和目标路径相同")
            return

        # 自动补全目标路径（如输入 E:\ 会自动变为 E:\test）
        target = resolve_target(source, target)

        # 确认迁移
        confirm = messagebox.askyesno(
            "确认迁移",
            f"确定要迁移文件夹吗？\n\n"
            f"源路径: {source}\n"
            f"目标路径: {target}\n\n"
            f"此操作将：\n"
            f"1. 移动文件夹到目标位置\n"
            f"2. 在原位置创建符号链接\n\n"
            f"请确保已备份重要数据！"
        )

        if not confirm:
            return

        # 清空日志
        self.clear_log()

        # 禁用按钮
        self.is_working = True
        self.migrate_btn.configure(state=tk.DISABLED)
        self.update_status("迁移中...")

        # 在新线程中执行迁移
        thread = threading.Thread(target=self.migrate, args=(source, target))
        thread.daemon = True
        thread.start()

    def migrate(self, source, target):
        """执行迁移"""
        try:
            self.log("=" * 50)
            self.log("开始迁移前检查...")
            self.log("=" * 50)

            # 执行检查
            errors = pre_check(source, target)
            if errors:
                self.log("\n❌ 迁移前检查失败：")
                for error in errors:
                    self.log(f"  • {error}")
                self.log("\n请修正上述问题后重试")
                self.update_status("检查失败")
                return

            self.log("✅ 迁移前检查通过")

            # 获取文件夹信息
            self.log("\n" + "=" * 50)
            self.log("文件夹信息：")
            self.log("=" * 50)
            folder_size = get_folder_size(source)
            self.log(f"  源路径：{source}")
            self.log(f"  目标路径：{target}")
            self.log(f"  文件夹大小：{format_size(folder_size)}")

            # 复制文件夹（带进度）
            self.log("\n" + "=" * 50)
            self.log("开始复制文件夹...")
            self.log("=" * 50)

            try:
                # 确保目标父目录存在
                target_parent = os.path.dirname(target)
                if not os.path.exists(target_parent):
                    os.makedirs(target_parent, exist_ok=True)

                # 使用带进度的复制函数
                file_count = copy_folder_with_progress(source, target)
                self.log(f"✅ 文件夹复制成功，共 {file_count} 个文件")
            except Exception as e:
                self.log(f"❌ 文件夹复制失败：{str(e)}")
                self.update_status("复制失败")
                return

            # 创建符号链接
            self.log("\n开始创建符号链接...")
            self.update_progress(100, '')

            try:
                os.symlink(target, source)
                self.log("✅ 符号链接创建成功")
            except OSError as e:
                # 符号链接失败，自动回滚：将文件夹移回原位置
                self.log(f"❌ 创建符号链接失败：{str(e)}")

                if "privilege" in str(e).lower() or "权限" in str(e):
                    self.log("原因：需要管理员权限")
                else:
                    self.log(f"错误详情：{str(e)}")

                self.log("\n🔄 正在自动回滚：将文件夹移回原位置...")
                try:
                    shutil.move(target, source)
                    self.log("✅ 回滚成功：文件夹已移回原位置")
                except Exception as rollback_error:
                    self.log(f"❌ 回滚失败：{str(rollback_error)}")
                    self.log(f"\n⚠️ 请手动恢复：move \"{target}\" \"{source}\"")

                self.log("\n请以管理员身份重新运行工具后重试")
                self.update_status("链接创建失败")
                return

            # 完成
            self.log("\n" + "=" * 50)
            self.log("🎉 迁移完成！")
            self.log("=" * 50)
            self.log(f"源文件夹：{source}")
            self.log(f"实际位置：{target}")
            self.log("符号链接已创建，原路径访问不受影响")

            self.update_progress(100, '')
            self.update_status("迁移完成")

            # 显示成功消息
            self.root.after(0, lambda: messagebox.showinfo(
                "迁移完成",
                "文件夹迁移成功！\n\n"
                f"源路径: {source}\n"
                f"目标路径: {target}\n\n"
                "符号链接已创建，原路径访问不受影响。"
            ))

        except Exception as e:
            self.log(f"\n❌ 迁移过程中发生错误：{str(e)}")
            logger.error(f"迁移失败: {str(e)}", exc_info=True)
            self.update_status("迁移失败")
        finally:
            self.is_working = False
            self.root.after(0, lambda: self.migrate_btn.configure(state=tk.NORMAL))
            self.reset_progress()


def main():
    """主函数"""
    # 检查管理员权限
    if not is_admin():
        print("=" * 50)
        print("⚠️  此工具需要管理员权限才能创建符号链接")
        print("=" * 50)
        print()
        print("正在请求管理员权限...")

        # 尝试请求管理员权限
        run_as_admin()
        return

    # 创建主窗口
    root = tk.Tk()

    # 设置DPI感知（Windows高分屏支持）
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    # 创建应用
    app = MigrateTool(root)

    # 运行主循环
    root.mainloop()


if __name__ == "__main__":
    main()
