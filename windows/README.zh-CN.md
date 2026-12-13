# Windows：无需服务器的手动同步

[English](README.md) · [Русский](README.ru.md) · **中文**

与机器人相同的同步，只是在下载好的导出文件上手动运行。项目的完整说明：[README](../docs/README.zh-CN.md)。

```bat
:: 只需一次，在仓库根目录执行
python -m venv .venv
.venv\Scripts\pip install -r requirements\requirements.txt
.venv\Scripts\pip install --no-deps .

:: 每次：从 PICOOC 导出数据，从邮件中下载文件，然后
windows\upload.bat            :: 使用“下载”文件夹中最新的导出文件
windows\upload.bat --dry-run  :: 只显示将要上传的内容
```

最后一条 `pip install` 会把本项目的命令以 `.exe` 的形式放进 `.venv\Scripts`：`upload.exe`、`signin.exe`、`delete-weight.exe`、`delete-bp.exe`。`upload.bat` 只是一个快捷方式：它从正确的文件夹运行 `upload.exe`，并让窗口保持打开；如果还没有完成安装，它会给出提示并停止。

首次运行会询问 Garmin 的邮箱和密码；令牌保存在 `%USERPROFILE%\.garminconnect`。
