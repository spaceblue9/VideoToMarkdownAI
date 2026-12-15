# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_dynamic_libs

datas = [('templates', 'templates'), ('tools\\ffmpeg\\bin\\ffmpeg.exe', 'tools\\ffmpeg\\bin'), ('tools\\ffmpeg\\bin\\ffprobe.exe', 'tools\\ffmpeg\\bin')]
binaries = []
datas += collect_data_files('tokenizers')
datas += collect_data_files('faster_whisper')
binaries += collect_dynamic_libs('ctranslate2')
binaries += collect_dynamic_libs('av')
binaries += collect_dynamic_libs('pyaudiowpatch')


a = Analysis(
    ['D:\\VideoToMarkdownAI\\entry_videomd.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=['pyaudiowpatch', 'keyring.backends.Windows'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='VideoToMarkdownAI',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='VideoToMarkdownAI',
)
