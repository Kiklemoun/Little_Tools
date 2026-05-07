import os

print("🚀 开始构建宇宙星轨日志 (本地离线版)...")

# 核心指令说明：
# -F: 生成单独一个干净的 exe
# -w: 隐藏运行时的黑色代码框
# -i: 指定你的软件专属图标 (注意必须是 .ico 格式)
# --add-data: 强行把你的所有本地图标打进去
# --collect-data: 【关键修复】命令 PyInstaller 把这些库里的内部模板/字典强行抓出来打包！
cmd = (
    'pyinstaller -F -w -i "icon/notebook.ico" '
    '--add-data "icon;icon" '
    '--collect-data pyvis '
    '--collect-data jieba '
    '--collect-data wordcloud '
    'main_noMQ.py'
)

print(f"正在执行命令:\n{cmd}\n\n请耐心等待大约 1-3 分钟，期间可能会疯狂滚动日志...")
os.system(cmd)

print("\n✅ 打包任务执行完毕！")
print("👉 请进入当前目录的 'dist' 文件夹，把里面的 'main_noMQ.exe' 发给你的朋友们吧！双击即可畅玩！")