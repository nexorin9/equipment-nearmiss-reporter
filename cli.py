#!/usr/bin/env python3
"""设备Near-Miss自述报告系统 - CLI入口脚本

入口点：通过 python cli.py 或直接运行本脚本调用核心引擎。
"""

import subprocess
import sys
from pathlib import Path

# 获取项目根目录（cli.py所在目录）
project_root = Path(__file__).parent.resolve()

# 确保在项目根目录执行
sys.path.insert(0, str(project_root / "src"))

# 使用 subprocess 调用，保持 Windows 兼容性
# 注意：这里通过 -m 方式调用 src.cli 模块
result = subprocess.run(
    [sys.executable, "-m", "src.cli"] + sys.argv[1:],
    cwd=str(project_root),
    pass_fds=False,
)
sys.exit(result.returncode)
