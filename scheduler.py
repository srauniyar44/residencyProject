import os
import sys
import shlex
import signal
import subprocess
import win32api
import win32con
import ctypes
from ctypes import wintypes
from scheduler import RoundRobinScheduler, PriorityScheduler
import threading
import time

ntdll = ctypes.WinDLL("ntdll")

NtSuspendProcess = ntdll.NtSuspendProcess
NtSuspendProcess.restype = wintypes.ULONG
NtSuspendProcess.argtypes = [wintypes.HANDLE]

NtResumeProcess = ntdll.NtResumeProcess
NtResumeProcess.restype = wintypes.ULONG
NtResumeProcess.argtypes = [wintypes.HANDLE]

class Shell:
    def __init__(self):
        self.jobs = []
        self.next_job_id = 1
        self.current_process = None
        self.current_cmd = None
        self.memory_manager = None
        self.user_mode = None  # 'admin' or 'user'

        self.builtins = {
            'cd': self.cmd_cd,
            'pwd': self.cmd_pwd,
            'exit': self.cmd_exit,
            'echo': self.cmd_echo,
            'clear': self.cmd_clear,
            'ls': self.cmd_ls,
            'cat': self.cmd_cat,
            'edit': self.cmd_edit,
            'mkdir': self.cmd_mkdir,
            'rmdir': self.cmd_rmdir,
            'rm': self.cmd_rm,
            'touch': self.cmd_touch,
            'kill': self.cmd_kill,
            'jobs': self.cmd_jobs,
            'fg': self.cmd_fg,
            'bg': self.cmd_bg,
            'run': self.cmd_run,
            'pause': self.cmd_pause,
            'srr': self.cmd_srr,
            'spri': self.cmd_spri,
            'runp': self.cmd_runp,
            'allocmem': self.cmd_allocmem,
            'accessmem': self.cmd_accessmem,
            'memstatus': self.cmd_memstatus,
            'procon': self.cmd_procon,
            'login': self.cmd_login,
            'whoami': self.cmd_whoami
        }

        self.restricted_commands = {'rm', 'kill', 'edit', 'allocmem', 'accessmem', 'memstatus', 'pause', 'spri', 'srr', 'runp'}

    def cmd_login(self, args):
        if len(args) != 1 or args[0] not in ('admin', 'user'):
            print("Usage: login <admin|user>")
            return
        self.user_mode = args[0]
        print(f"Logged in as {self.user_mode} mode.")

    def cmd_whoami(self, args):
        if self.user_mode:
            print(f"Current mode: {self.user_mode}")
        else:
            print("Not logged in. Use 'login <admin|user>'")

    def enforce_security(self, cmd):
        if self.user_mode == 'user' and cmd in self.restricted_commands:
            print(f"Access Denied: '{cmd}' is restricted in user mode.")
            return False
        return True

    def run(self):
        print("Welcome to Team 4's Operating System! Please log in (admin/user) to begin.")
        while not self.user_mode:
            line = input("login > ").strip()
            self.cmd_login(line.split())

        print("Enter a command to start")
        while True:
            try:
                cwd = os.getcwd()
                line = input(f'{cwd} > ').strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not line:
                continue

            background = line.endswith('&')
            if background:
                line = line[:-1].strip()

            parts = shlex.split(line)
            if not parts:
                continue
            cmd, *args = parts

            if cmd in self.builtins:
                if self.enforce_security(cmd):
                    self.builtins[cmd](args)
            else:
                self.launch_cmd(parts, background)

    # Add remaining methods from original script here (unchanged) ...

if __name__ == '__main__':
    Shell().run()
