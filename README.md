# momo_wx

在这台已登录的微信 **4.1.8.107** 上读当前这一屏，并给允许列表里的会话发文字、图片和视频。不解密本地数据库，不改微信进程。

微信可以放在另一个桌面。缩在任务栏时，发送前会在原来的桌面上展开，不抢当前窗口。缩进托盘、主窗口都不在时不会硬弹出来。

`config.json` 不进仓库。示例允许列表是「文件传输助手」。

## 已经做成的

- 发文字。左侧看得到就点那一行；看不到就在微信窗口里搜索。写字和点发送都不占用你的键盘。发完切回原来的会话。
- 发本地图片和视频。剪贴板粘贴后再点发送，不打开文件选择框。
- 读当前打开的会话里这一屏气泡，以及左侧当前能看到的会话名字。不切换会话。

## 还没有

- 读到的图片和视频不是原文件，链接没有单独的网址。
- 不翻历史，不滚出当前这一屏列表以外的会话，除非搜索能打开。
- MCP 还只有文字发送。图片和视频走命令行 `--file`。

## 安装

wxauto4 41.1.7 的安装包在 `vendor/wxauto4-41.1.7-cp313-cp313-win_amd64.whl`，同目录还有它的依赖轮子。这是 Python 3.13、Windows 64 位的包。安装时优先用这份本地包，不从网上再下 wxauto4。

微信 4.1 安装包在 Release：`WeChatWin_4.1.8.107.exe`、`WeChatWin_4.1.9.exe`。两个文件都超过 100MB，不放进 Git 历史。

```powershell
py -3.13 -m pip install --find-links vendor -r requirements.txt
```

## 命令

```powershell
py -3.13 -m momo_wx status
py -3.13 -m momo_wx send --who 文件传输助手 --text "你好"
py -3.13 -m momo_wx send --who 文件传输助手 --file C:\path\to\picture.png
py -3.13 -m momo_wx.mcp_server
```

## MCP

这是标准的 stdio MCP 服务，不绑某一个客户端。Claude Desktop、Cursor、VS Code 或其他能启动本地命令的 MCP 客户端，都用同一段配置，见 `mcp.example.json`。

三个工具：`wechat_status`、`wechat_read_open`、`wechat_send_text`。

`look` 仍会把微信拉到前台再截图，那是旧的画面路径，不是现在的发送路径。
