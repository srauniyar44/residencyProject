import os
import sys
import shlex
import signal
import subprocess
import win32api
import win32con
import ctypes
from ctypes import wintypes
#from scheduler import RoundRobinScheduler, PriorityScheduler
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
        self.jobs = []  # initializing job array to help with process management
        self.next_job_id = 1  # initializing first job id as 1 for first job    
        self.current_process = None  # initializing current variable as null to track current process
        self.current_cmd = None  # initializing current command variable as null to track current command
        self.user_mode = None  # 'admin' or 'user'
        self.memory_manager = None

        # Define lists of commands that are supported by the OS
        self.restricted_commands = {'rm', 'kill', 'edit', 'allocmem', 'accessmem', 'memstatus', 'pause', 'spri', 'srr', 'runp'}

        self.builtins = {
            'cd': self.cmd_cd,  # change directory
            'pwd': self.cmd_pwd,  # print current working directory
            'exit': self.cmd_exit,  # terminate the shell
            'echo': self.cmd_echo,  # print specified text to the terminal
            'clear': self.cmd_clear,  # clear the terminal screen
            'ls': self.cmd_ls,  # list files in the current directory
            'cat': self.cmd_cat,  # display contents of a file
            'edit': self.cmd_edit,  # edit the contents of a file
            'mkdir': self.cmd_mkdir,  # create new directory
            'rmdir': self.cmd_rmdir,  # remove empty directory
            'rm': self.cmd_rm,  # remove file
            'touch': self.cmd_touch,  # create a new empty file or edit timestamp of existing file
            'kill': self.cmd_kill,  # terminate process by processId
            'jobs': self.cmd_jobs,  # list all background jobs
            'fg': self.cmd_fg,  # bring a background job to the foreground
            'bg': self.cmd_bg,  # resume stopped job in the background
            'run': self.cmd_run,  # Run a python program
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

    def cmd_procon(self, args):
        from sync_module import ProducerConsumer
        buffer_size = 5  # default
        if len(args) == 1 and args[0].isdigit():
            print("Using provided buffer size:", args[0])
            buffer_size = int(args[0])

        pc = ProducerConsumer(buffer_size=buffer_size)
        pc.start()
        print(f"Producer-Consumer simulation started with buffer size {buffer_size}.")
        print("Note: Threads run in the background. Use Ctrl+C to stop the shell.")

    def cmd_allocmem(self, args):
        if len(args) != 1 or args[0] not in ('FIFO', 'LRU'):
            print("Usage: allocmem <FIFO|LRU>")
            return
        from memory_manager import MemoryManager
        self.memory_manager = MemoryManager(replacement_policy=args[0])
        print(f"Memory manager initialized with policy: {args[0]}")

    def cmd_accessmem(self, args):
        if self.memory_manager is None:
            print("Memory manager not initialized. Use 'allocmem' first.")
            return
        if len(args) != 2:
            print("Usage: accessmem <pid> <page_num>")
            return
        try:
            pid = int(args[0])
            page_num = int(args[1])
            self.memory_manager.access_page(pid, page_num)
        except ValueError:
            print("accessmem: pid and page_num must be integers")

    def cmd_memstatus(self, args):
        if self.memory_manager is None:
            print("Memory manager not initialized.")
            return
        self.memory_manager.print_status()

    def run(self):
        print("Welcome to Team 4's Operating System! Please log in (admin/user) to begin.")
        while not self.user_mode:
            try:
                line = input("login > ").strip()
                self.cmd_login(line.split())
            except (EOFError, KeyboardInterrupt):
                print()
                return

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

            if '|' in line:
                cmds = [shlex.split(c.strip()) for c in line.split('|')]
                self.run_pipeline(cmds)
                continue

            parts = shlex.split(line)
            if not parts:
                continue
            cmd, *args = parts

            if cmd in self.builtins:
                if self.enforce_security(cmd):
                    self.builtins[cmd](args)
            else:
                self.launch_cmd(parts, background)
    def launch_cmd(self, parts, background):  # method to start the command line shell
        try:
            proc = subprocess.Popen(
                parts,
                preexec_fn=os.setpgrp if hasattr(os, 'setpgrp') else None
            )
        except FileNotFoundError:
            print(f"{parts[0]}: command not found")
            return
        except Exception as e:
            print(f"Error launching '{parts[0]}': {e}")
            return

        self.current_process = proc
        self.current_cmd = ' '.join(parts)

        if background:
            self.jobs.append({
                'id': self.next_job_id,
                'proc': proc,
                'cmd': self.current_cmd,
                'status': 'Running'
            })
            print(f"[{self.next_job_id}] {proc.pid}")
            self.next_job_id += 1
            self.current_process = None
        else:
            proc.wait()
            self.current_process = None

    #============START OF IMPLEMENTATION OF COMMAND FUNCTIONS=================#

    def enforce_security(self, cmd):
        if self.user_mode == 'user' and cmd in self.restricted_commands:
            print(f"Access Denied: '{cmd}' is restricted in user mode.")
            return False
        return True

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

    def cmd_cd(self, args):
        try:
            os.chdir(args[0] if args else os.path.expanduser('~'))
        except Exception as e:
            print(f"cd: {e}")

    def cmd_pwd(self, args):
        print(os.getcwd())

    def cmd_exit(self, args):
        print("Thanks for using Team 4's OS, see you next time")
        sys.exit(0)

    def cmd_echo(self, args):
        print(' '.join(args))

    def cmd_clear(self, args):
        if sys.platform.startswith('win'):
            os.system('cls')
        else:
            os.system('clear')
        print(f"Terminal cleared")

    def cmd_ls(self, args):
        try:
            curr_dir = "."
            files = []
            entries = os.listdir(curr_dir)
            for entry in entries:
                full_path = os.path.join(curr_dir, entry)
                if os.path.isfile(full_path):
                    files.append(entry)

            for filename in files:
                print(filename)
        except Exception as e:
            print(f"ls: {e}")

    def cmd_cat(self, args):
        try:
            with open(args[0], 'r') as f:
                content = f.read()
                print(content)
        except FileNotFoundError:
            print(f"File Not Found")
        except Exception as e:
            print(f"An error occurred: {e}")

    def cmd_edit(self, args):
        filename = args[0]
        try:
            with open(filename, 'r') as f:  # try opening file
                existing = f.read().splitlines()
        except FileNotFoundError:
            existing = []  # if file does not exist, create one
        print("File editor: Enter '.save' to save and exit or '.exit' to cancel.\n")
        for line in existing:
            print(line)
        new_lines = []
        while True:
            try:
                inp = input()
            except (EOFError, KeyboardInterrupt):
                print()
                print("Edit canceled.")
                return
            if inp == '.save':
                try:
                    with open(filename, 'w') as f:
                        f.write('\n'.join(new_lines) + '\n')
                    print(f"File '{filename}' saved.")
                except Exception as e:
                    print(f"edit: failed to save {filename}: {e}")
                return
            elif inp == '.exit':
                print("Edit canceled.")
                return
            else:
                new_lines.append(inp)

    def cmd_mkdir(self, args):
        try:
            os.mkdir(args[0])
            print(f"Directory '{args[0]}' created successfully.")
        except FileExistsError:
            print(f"Directory '{args[0]}' already exists.")
        except OSError as e:
            print(f"Error creating directory: {e}")

    def cmd_rmdir(self, args):
        try:
            os.rmdir(args[0])
            print(f"Directory '{args[0]}' removed successfully.")
        except FileNotFoundError:
            print(f"Directory '{args[0]}' not found.")
        except OSError as e:
            print(f"Error removing directory: {e}")

    def cmd_rm(self, args):
        try:
            os.remove(args[0])
            print(f"File '{args[0]}' removed successfully.")
        except FileNotFoundError:
            print(f"File '{args[0]}' not found.")
        except IsADirectoryError:
            print(f"'{args[0]}' is a directory. Use rmdir to remove directories.")
        except OSError as e:
            print(f"Error removing file: {e}")

    def cmd_touch(self, args):
        try:
            with open(args[0], 'a'):
                os.utime(args[0], None)
            print(f"File '{args[0]}' touched successfully.")
        except OSError as e:
            print(f"Error touching file: {e}")

    def cmd_kill(self, args):
        try:
            jid = int(args[0])
        except (IndexError, ValueError):
            print("kill: missing or invalid job ID")
            return

        for job in self.jobs:
            if job['id'] == jid:
                proc = job['proc']
                if proc.poll() is not None:
                    print(f"kill: job {jid} is already terminated")
                    return
                try:
                    try:
                        os.kill(proc.pid, signal.SIGTERM)
                    except Exception:
                        # Fallback for Windows
                        handle = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, proc.pid)
                        win32api.TerminateProcess(handle, -1)
                        win32api.CloseHandle(handle)

                    job['status'] = 'Killed'
                    print(f"Job [{jid}] (PID {proc.pid}) terminated.")
                    return
                except Exception as e:
                    print(f"kill: failed to terminate job {jid}: {e}")
                    return

        print(f"kill: job {jid} not found")

    def cmd_jobs(self, args):
        if not self.jobs:
            print("No jobs found")
        for job in self.jobs:
            print(f"[{job['id']}] | {job['status']} | {job['cmd']}")

    def cmd_fg(self, args):
        jid = int(args[0])
        for job in list(self.jobs):
            if job['id'] == jid:
                proc = job['proc']
                try:
                    os.kill(proc.pid, signal.SIGCONT)
                except Exception:
                    pass
                print(f"Bringing process to the foreground: {jid}")
                proc.wait()
                return
        print(f"fg: job {jid} not found")

    def cmd_bg(self, args):
        try:
            jid = int(args[0])
        except (IndexError, ValueError):
            print("bg: missing or invalid job id")
            return

        for job in self.jobs:
            if job['id'] == jid:
                proc = job['proc']
                if proc.poll() is None:
                    try:
                        handle = win32api.OpenProcess(win32con.PROCESS_ALL_ACCESS, False, proc.pid)
                        NtResumeProcess(handle.handle)
                        win32api.CloseHandle(handle)
                        job['status'] = 'Running'  # Changing the status to running for resumed job
                        print(f"[{jid}] {proc.pid} resumed in background")
                    except Exception as e:
                        print(f"bg: failed to resume job [{jid}]: {e}")
                else:
                    print(f"bg: job [{jid}] is not running")
                return

        print(f"bg: job {jid} not found")

    def cmd_run(self, args):
        path = args[0]
        if not os.path.exists(path):
            print(f"run: file not found: {path}")
            return
        if path.endswith('.py'):
            cmd = [sys.executable, path] + args[1:]
        else:
            cmd = [path] + args[1:]
        try:
            proc = subprocess.Popen(cmd, preexec_fn=os.setpgrp if hasattr(os, 'setpgrp') else None)
            now = time.time()
            self.jobs.append({
                'id': self.next_job_id,
                'proc': proc,
                'cmd': ' '.join(cmd),
                'status': 'Running',
                'create_time': now,
                'first_scheduled': None,
                'run_time': 0.0,
                'completion_time': None
            })
            print(f"[{self.next_job_id}] {proc.pid}")
            self.next_job_id += 1
        except Exception as e:
            print(f"run: failed to execute {path}: {e}")

    def cmd_runp(self, args):
        if len(args) < 2:
            print("Usage: runp <priority> <path> [args...]")
            return

        try:
            prio = int(args[0])
        except ValueError:
            print("runp: priority must be an integer")
            return

        path, *rest = args[1:]
        cmd = [sys.executable, path] + rest if path.endswith('.py') else [path] + rest

        try:
            proc = subprocess.Popen(
                cmd,
                preexec_fn=os.setpgrp if hasattr(os, 'setpgrp') else None
            )
            now = time.time()
            self.jobs.append({
                'id': self.next_job_id,
                'proc': proc,
                'cmd': ' '.join(cmd),
                'status': 'Running',
                'priority': prio,
                'create_time': now,
                'first_scheduled': None,
                'run_time': 0.0,
                'completion_time': None
            })
            print(f"[{self.next_job_id}] {proc.pid} (priority {prio})")
            self.next_job_id += 1
        except Exception as e:
            print(f"runp: failed to execute {' '.join(cmd)}: {e}")

    def cmd_pause(self, args):
        try:
            jid = int(args[0])
        except (IndexError, ValueError):
            print("pause: missing or invalid job id")
            return

        for job in self.jobs:
            if job['id'] == jid:
                proc = job['proc']
                if proc.poll() is None:
                    try:
                        handle = win32api.OpenProcess(win32con.PROCESS_ALL_ACCESS, False, proc.pid)
                        NtSuspendProcess(handle.handle)
                        win32api.CloseHandle(handle)
                        job['status'] = 'Paused'  # Setting status as paused
                        print(f"Job [{jid}] paused")
                    except Exception as e:
                        print(f"pause: failed to pause job [{jid}]: {e}")
                else:
                    print(f"pause: job [{jid}] is not running")
                return

        print(f"pause: job {jid} not found")

    def cmd_srr(self, args):
        try:
            from scheduler import RoundRobinScheduler, PriorityScheduler
            q = float(args[0])
        except:
            print("Usage: srr <quantum>")
            return
        RoundRobinScheduler(self.jobs, q).run()

    def cmd_spri(self, args):
        from scheduler import RoundRobinScheduler, PriorityScheduler
        scheduler = PriorityScheduler(self.jobs)  # creating the scheduler, will need to start it in a thread for dynamic scheduling
        t = threading.Thread(target=scheduler.run, daemon=True)  # Initialize the thread
        t.start()  # start the thread
        print("Priority scheduler started in background.")


    def run_pipeline(self, commands):
        """Run commands connected by pipes (e.g., ls | grep py)"""
        processes = []
        prev_pipe = None

        for i, cmd in enumerate(commands):
            if not cmd:
                continue
            if i == 0:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
            elif i == len(commands) - 1:
                p = subprocess.Popen(cmd, stdin=prev_pipe.stdout)
            else:
                p = subprocess.Popen(cmd, stdin=prev_pipe.stdout, stdout=subprocess.PIPE)

            if prev_pipe:
                prev_pipe.stdout.close()
            prev_pipe = p
            processes.append(p)

        processes[-1].wait()


if __name__ == '__main__':
    Shell().run()