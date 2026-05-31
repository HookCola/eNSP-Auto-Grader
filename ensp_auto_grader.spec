# -*- mode: python ; coding: utf-8 -*-

# PyInstaller 配置文件
# 使用方法: pyinstaller ensp_auto_grader.spec

import glob
import os

block_cipher = None

# 当前目录
current_dir = os.path.abspath('.')
build_target = os.environ.get('ENSP_BUILD_TARGET', 'win').lower()


def collect_runtime_datas(target: str):
    runtime_datas = []
    runtime_root = 'llama_cpp'

    if not os.path.exists(runtime_root):
        return runtime_datas

    server_name = 'llama-server.exe' if target == 'win' else 'llama-server'
    server_path = os.path.join(runtime_root, server_name)
    if os.path.exists(server_path):
        runtime_datas.append((server_path, 'llama_cpp'))

    if target == 'win':
        lib_patterns = ['*.dll']
    elif target == 'linux':
        lib_patterns = ['*.so', '*.so.*']
    else:
        lib_patterns = ['*.dylib']

    for pattern in lib_patterns:
        for lib_path in glob.glob(os.path.join(runtime_root, pattern)):
            if os.path.isfile(lib_path):
                runtime_datas.append((lib_path, 'llama_cpp'))

    return runtime_datas


# 数据文件（打包到 exe 中）
datas = [
    ('core', 'core'),
    ('resources', 'resources'),
    ('llama_cpp/models', 'llama_cpp/models') if os.path.exists('llama_cpp/models') else None,
]

runtime_datas = collect_runtime_datas(build_target)
datas.extend(runtime_datas)

# 过滤掉 None 值
datas = [d for d in datas if d is not None]

# 分析配置
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'PySide6',
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'netmiko',
        'netmiko.base_connection',
        'netmiko.cisco',
        'netmiko.huawei',
        'requests',
        'paramiko',
        'textfsm',
        'scp',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ensp_auto_grader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='resources/icons/app_icon.ico' if os.path.exists('resources/icons/app_icon.ico') else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ensp_auto_grader',
)
