# 磁盘文件夹迁移工具

用于将文件夹迁移到其他磁盘，通过创建符号链接（mklink）释放空间。

## 功能特点

- Web 界面，美观易用
- 迁移进度实时显示
- 完善的迁移前检查
- 符号链接失败自动回滚
- 无需安装额外依赖

## 使用方法

**双击 `run_as_admin.bat` 即可启动**（需要管理员权限）

浏览器会自动打开工具界面，输入源路径和目标路径，点击"开始迁移"即可。

## 目录结构

```
disk_tool/
├── run_as_admin.bat         # 启动入口（双击运行）
├── README.md                # 本文档
├── article.md               # 介绍文章
└── src/                     # 源码目录
    ├── migrate_tool.py      # 桌面版
    ├── server.py            # Web版服务端
    ├── migration_core.py    # 核心逻辑
    └── index.html           # Web前端
```

## 工作原理

**迁移前：**
```
C:\Users\xxx\AppData\Local\Temp  (占用 5GB)
```

**迁移后：**
```
D:\MigratedFolders\Temp  (实际存储，占用 5GB)
C:\Users\xxx\AppData\Local\Temp  (符号链接，不占空间)
```

## 常见问题

**Q: 为什么需要管理员权限？**
A: Windows 创建符号链接需要管理员权限。

**Q: 迁移后原路径还能访问吗？**
A: 可以，符号链接自动重定向，对用户透明。

**Q: 文件被占用怎么办？**
A: 关闭占用文件的程序后再迁移。

## 许可证

MIT License
