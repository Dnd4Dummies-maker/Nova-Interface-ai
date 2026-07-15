import os
import shutil
import subprocess
import platform
import math
import urllib.parse
import urllib.request
from datetime import datetime
from config import config


class Tool:
    def __init__(self, name: str, description: str, function):
        self.name = name
        self.description = description
        self.function = function

    def execute(self, **kwargs) -> str:
        try:
            return self.function(**kwargs)
        except Exception as e:
            return f"Error: {str(e)}"


class ToolRegistry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        self.register(Tool(
            name="run_command",
            description="Execute a shell command",
            function=self._run_command
        ))
        self.register(Tool(
            name="read_file",
            description="Read contents of a file",
            function=self._read_file
        ))
        self.register(Tool(
            name="write_file",
            description="Write content to a file",
            function=self._write_file
        ))
        self.register(Tool(
            name="list_directory",
            description="List files in a directory",
            function=self._list_directory
        ))
        self.register(Tool(
            name="get_time",
            description="Get current date and time",
            function=self._get_time
        ))
        self.register(Tool(
            name="get_system_info",
            description="Get system information",
            function=self._get_system_info
        ))
        self.register(Tool(
            name="web_search",
            description="Search the web using DuckDuckGo",
            function=self._web_search
        ))
        self.register(Tool(
            name="copy_file",
            description="Copy a file to a new location",
            function=self._copy_file
        ))
        self.register(Tool(
            name="move_file",
            description="Move or rename a file",
            function=self._move_file
        ))
        self.register(Tool(
            name="delete_file",
            description="Delete a file (moves to recycle bin concept: renames to .deleted first for safety)",
            function=self._delete_file
        ))
        self.register(Tool(
            name="create_directory",
            description="Create a directory (including parent dirs)",
            function=self._create_directory
        ))
        self.register(Tool(
            name="list_processes",
            description="List running processes with PID and name",
            function=self._list_processes
        ))
        self.register(Tool(
            name="kill_process",
            description="Kill a process by PID",
            function=self._kill_process
        ))
        self.register(Tool(
            name="get_env",
            description="Get an environment variable value",
            function=self._get_env
        ))
        self.register(Tool(
            name="set_env",
            description="Set an environment variable for the current session",
            function=self._set_env
        ))
        self.register(Tool(
            name="git_status",
            description="Run git status in a directory",
            function=self._git_status
        ))
        self.register(Tool(
            name="git_log",
            description="Show recent git log in a directory",
            function=self._git_log
        ))
        self.register(Tool(
            name="git_commit",
            description="Stage all changes and commit with a message",
            function=self._git_commit
        ))
        self.register(Tool(
            name="run_python",
            description="Run a Python script file",
            function=self._run_python
        ))
        self.register(Tool(
            name="pip_install",
            description="Install a Python package with pip",
            function=self._pip_install
        ))
        self.register(Tool(
            name="get_clipboard",
            description="Get the current clipboard text contents",
            function=self._get_clipboard
        ))
        self.register(Tool(
            name="set_clipboard",
            description="Set clipboard text contents",
            function=self._set_clipboard
        ))
        self.register(Tool(
            name="take_screenshot",
            description="Take a screenshot and save to a file path",
            function=self._take_screenshot
        ))
        self.register(Tool(
            name="calculate",
            description="Evaluate a math expression (e.g. 2+2, sqrt(144), sin(3.14))",
            function=self._calculate
        ))
        self.register(Tool(
            name="url_fetch",
            description="Fetch text content from a URL",
            function=self._url_fetch
        ))

    def register(self, tool: Tool):
        self.tools[tool.name] = tool

    def get_tool_descriptions(self) -> str:
        return "\n".join([f"- {t.name}: {t.description}" for t in self.tools.values()])

    def execute_tool(self, name: str, **kwargs) -> str:
        if name in self.tools:
            return self.tools[name].execute(**kwargs)
        return f"Unknown tool: {name}"

    def _run_command(self, command: str = "") -> str:
        if not command:
            return "No command provided"
        dangerous_commands = ["rm -rf", "format", "del /f", "shutdown"]
        if any(cmd in command.lower() for cmd in dangerous_commands):
            return "Command blocked for safety reasons"
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=30
            )
            output = result.stdout
            if result.stderr:
                output += f"\nStderr: {result.stderr}"
            return output[:2000] if output else "Command executed successfully"
        except subprocess.TimeoutExpired:
            return "Command timed out after 30 seconds"

    def _read_file(self, path: str = "") -> str:
        if not path:
            return "No file path provided"
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            return content[:5000] if content else "File is empty"
        except FileNotFoundError:
            return f"File not found: {path}"
        except Exception as e:
            return f"Error reading file: {str(e)}"

    def _write_file(self, path: str = "", content: str = "") -> str:
        if not path:
            return "No file path provided"
        try:
            os.makedirs(os.path.dirname(path) if os.path.dirname(path) else '.', exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Successfully wrote to {path}"
        except Exception as e:
            return f"Error writing file: {str(e)}"

    def _list_directory(self, path: str = ".") -> str:
        try:
            items = os.listdir(path)
            return "\n".join(items) if items else "Directory is empty"
        except Exception as e:
            return f"Error listing directory: {str(e)}"

    def _get_time(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _get_system_info(self) -> str:
        return f"OS: {platform.system()} {platform.release()}\nMachine: {platform.machine()}\nProcessor: {platform.processor()}"

    def _web_search(self, query: str = "") -> str:
        if not query:
            return "No search query provided"
        try:
            import webbrowser
            opera_path = None
            possible_paths = [
                r"C:\Program Files\Opera\launcher.exe",
                r"C:\Program Files (x86)\Opera\launcher.exe",
                os.path.expanduser(r"~\AppData\Local\Programs\Opera\launcher.exe"),
            ]
            for path in possible_paths:
                if os.path.exists(path):
                    opera_path = path
                    break
            search_url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
            if opera_path:
                webbrowser.register('opera', None, webbrowser.BackgroundBrowser(opera_path))
                webbrowser.get('opera').open(search_url)
                return f"Opened Opera with search: {query}"
            else:
                webbrowser.open(search_url)
                return f"Opened browser with search: {query} (Opera not found, used default)"
        except Exception as e:
            return f"Search error: {str(e)}"

    def _copy_file(self, source: str = "", destination: str = "") -> str:
        if not source or not destination:
            return "Both source and destination paths are required"
        if not os.path.exists(source):
            return f"Source not found: {source}"
        try:
            if os.path.isdir(source):
                shutil.copytree(source, destination)
                return f"Copied directory {source} -> {destination}"
            else:
                os.makedirs(os.path.dirname(destination) if os.path.dirname(destination) else '.', exist_ok=True)
                shutil.copy2(source, destination)
                return f"Copied file {source} -> {destination}"
        except Exception as e:
            return f"Copy error: {str(e)}"

    def _move_file(self, source: str = "", destination: str = "") -> str:
        if not source or not destination:
            return "Both source and destination paths are required"
        if not os.path.exists(source):
            return f"Source not found: {source}"
        try:
            os.makedirs(os.path.dirname(destination) if os.path.dirname(destination) else '.', exist_ok=True)
            shutil.move(source, destination)
            return f"Moved {source} -> {destination}"
        except Exception as e:
            return f"Move error: {str(e)}"

    def _delete_file(self, path: str = "") -> str:
        if not path:
            return "No file path provided"
        if not os.path.exists(path):
            return f"Path not found: {path}"
        protected = [os.path.expanduser("~"), "C:\\Windows", "C:\\Program Files"]
        real = os.path.realpath(path)
        for p in protected:
            if real.lower().startswith(p.lower()):
                return f"Blocked: cannot delete protected path {p}"
        try:
            deleted_path = path + ".deleted"
            if os.path.exists(deleted_path):
                os.remove(deleted_path)
            os.rename(path, deleted_path)
            return f"Deleted (renamed to .deleted): {path}"
        except Exception as e:
            return f"Delete error: {str(e)}"

    def _create_directory(self, path: str = "") -> str:
        if not path:
            return "No directory path provided"
        try:
            os.makedirs(path, exist_ok=True)
            return f"Created directory: {path}"
        except Exception as e:
            return f"Error creating directory: {str(e)}"

    def _list_processes(self) -> str:
        try:
            if platform.system() == "Windows":
                result = subprocess.run(
                    ["tasklist", "/FO", "CSV"],
                    capture_output=True, text=True, timeout=10
                )
                lines = result.stdout.strip().split("\n")
                return "\n".join(lines[:30]) if len(lines) > 1 else "No processes found"
            else:
                result = subprocess.run(
                    ["ps", "aux", "--sort=-pcpu"],
                    capture_output=True, text=True, timeout=10
                )
                lines = result.stdout.strip().split("\n")
                return "\n".join(lines[:30]) if lines else "No processes found"
        except Exception as e:
            return f"Error listing processes: {str(e)}"

    def _kill_process(self, pid: str = "") -> str:
        if not pid:
            return "No PID provided"
        try:
            pid_int = int(pid)
            if platform.system() == "Windows":
                result = subprocess.run(
                    ["taskkill", "/PID", pid, "/F"],
                    capture_output=True, text=True, timeout=10
                )
            else:
                result = subprocess.run(
                    ["kill", "-9", pid],
                    capture_output=True, text=True, timeout=10
                )
            output = result.stdout + result.stderr
            return output.strip() if output.strip() else f"Sent kill signal to PID {pid}"
        except ValueError:
            return "Invalid PID: must be a number"
        except Exception as e:
            return f"Error killing process: {str(e)}"

    def _get_env(self, variable: str = "") -> str:
        if not variable:
            return "No variable name provided"
        value = os.environ.get(variable)
        if value is None:
            return f"Environment variable '{variable}' not found"
        return f"{variable}={value}"

    def _set_env(self, variable: str = "", value: str = "") -> str:
        if not variable:
            return "No variable name provided"
        os.environ[variable] = value
        return f"Set {variable}={value}"

    def _git_status(self, path: str = ".") -> str:
        try:
            result = subprocess.run(
                ["git", "status", "--short"],
                capture_output=True, text=True, timeout=15, cwd=path
            )
            output = result.stdout.strip()
            stderr = result.stderr.strip()
            if stderr and "not a git repository" in stderr.lower():
                return f"Not a git repository: {path}"
            return output if output else "Working tree clean"
        except Exception as e:
            return f"Git error: {str(e)}"

    def _git_log(self, path: str = ".") -> str:
        try:
            result = subprocess.run(
                ["git", "log", "--oneline", "-15"],
                capture_output=True, text=True, timeout=15, cwd=path
            )
            output = result.stdout.strip()
            stderr = result.stderr.strip()
            if stderr and "not a git repository" in stderr.lower():
                return f"Not a git repository: {path}"
            return output if output else "No commits found"
        except Exception as e:
            return f"Git error: {str(e)}"

    def _git_commit(self, message: str = "", path: str = ".") -> str:
        if not message:
            return "Commit message is required"
        try:
            subprocess.run(["git", "add", "-A"], capture_output=True, text=True, cwd=path, timeout=15)
            result = subprocess.run(
                ["git", "commit", "-m", message],
                capture_output=True, text=True, timeout=15, cwd=path
            )
            output = result.stdout.strip()
            stderr = result.stderr.strip()
            if output:
                return output
            if stderr:
                return stderr
            return "Commit completed"
        except Exception as e:
            return f"Git error: {str(e)}"

    def _run_python(self, path: str = "") -> str:
        if not path:
            return "No script path provided"
        if not os.path.exists(path):
            return f"Script not found: {path}"
        try:
            result = subprocess.run(
                ["python", path],
                capture_output=True, text=True, timeout=30
            )
            output = result.stdout
            if result.stderr:
                output += f"\nStderr: {result.stderr}"
            return output[:3000] if output else "Script executed (no output)"
        except subprocess.TimeoutExpired:
            return "Script timed out after 30 seconds"
        except Exception as e:
            return f"Error running script: {str(e)}"

    def _pip_install(self, package: str = "") -> str:
        if not package:
            return "No package name provided"
        try:
            result = subprocess.run(
                ["pip", "install", package],
                capture_output=True, text=True, timeout=120
            )
            output = result.stdout
            if result.stderr:
                output += f"\n{result.stderr}"
            return output[:2000] if output else "Install completed"
        except subprocess.TimeoutExpired:
            return "Install timed out after 2 minutes"
        except Exception as e:
            return f"Pip error: {str(e)}"

    def _get_clipboard(self) -> str:
        try:
            if platform.system() == "Windows":
                result = subprocess.run(
                    ["powershell", "-command", "Get-Clipboard"],
                    capture_output=True, text=True, timeout=10
                )
                return result.stdout.strip() or "Clipboard is empty"
            else:
                result = subprocess.run(
                    ["xclip", "-selection", "clipboard", "-o"],
                    capture_output=True, text=True, timeout=10
                )
                return result.stdout.strip() or "Clipboard is empty"
        except Exception as e:
            return f"Clipboard error: {str(e)}"

    def _set_clipboard(self, text: str = "") -> str:
        try:
            if platform.system() == "Windows":
                subprocess.run(
                    ["powershell", "-command", f"Set-Clipboard -Value '{text.replace(chr(39), chr(39)+chr(39))}'"],
                    capture_output=True, text=True, timeout=10
                )
            else:
                subprocess.run(
                    ["xclip", "-selection", "clipboard"],
                    input=text, capture_output=True, text=True, timeout=10
                )
            return f"Clipboard set: {text[:50]}{'...' if len(text) > 50 else ''}"
        except Exception as e:
            return f"Clipboard error: {str(e)}"

    def _take_screenshot(self, path: str = "") -> str:
        if not path:
            path = os.path.join(os.getcwd(), "screenshot.png")
        try:
            if platform.system() == "Windows":
                try:
                    from PIL import ImageGrab
                    img = ImageGrab.grab()
                    img.save(path)
                    return f"Screenshot saved to {path}"
                except ImportError:
                    subprocess.run(
                        ["powershell", "-command",
                         f"Add-Type -AssemblyName System.Windows.Forms; "
                         f"[System.Windows.Forms.Screen]::PrimaryScreen | ForEach-Object {{ "
                         f"$bmp = New-Object System.Drawing.Bitmap($_.Bounds.Width, $_.Bounds.Height); "
                         f"$gfx = [System.Drawing.Graphics]::FromImage($bmp); "
                         f"$gfx.CopyFromScreen($_.Bounds.Location, [System.Drawing.Point]::Empty, $_.Bounds.Size); "
                         f"$bmp.Save('{path}') }}"],
                        capture_output=True, text=True, timeout=15
                    )
                    if os.path.exists(path):
                        return f"Screenshot saved to {path}"
                    return "Screenshot taken but could not save (install Pillow for file saving)"
            else:
                subprocess.run(
                    ["gnome-screenshot", "-f", path],
                    capture_output=True, text=True, timeout=15
                )
                return f"Screenshot saved to {path}" if os.path.exists(path) else "Screenshot failed"
        except Exception as e:
            return f"Screenshot error: {str(e)}"

    def _calculate(self, expression: str = "") -> str:
        if not expression:
            return "No expression provided"
        allowed_names = {
            "abs": abs, "round": round, "min": min, "max": max,
            "sum": sum, "len": len, "int": int, "float": float,
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "sqrt": math.sqrt, "log": math.log, "log10": math.log10,
            "pi": math.pi, "e": math.e, "ceil": math.ceil, "floor": math.floor,
            "pow": pow,
        }
        try:
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            return f"{expression} = {result}"
        except Exception as e:
            return f"Calculation error: {str(e)}"

    def _url_fetch(self, url: str = "") -> str:
        if not url:
            return "No URL provided"
        try:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                content = resp.read().decode("utf-8", errors="replace")
            text = ""
            import re
            text = re.sub(r"<script[^>]*>.*?</script>", "", content, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            return text[:3000] if text else "No text content found"
        except Exception as e:
            return f"Fetch error: {str(e)}"