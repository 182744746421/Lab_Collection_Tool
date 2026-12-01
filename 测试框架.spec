# -*- mode: python ; coding: utf-8 -*-
"""靶场工具 打包配置（PyInstaller onedir）

产物：dist\靶场工具\靶场工具.exe
图标：assets\app.ico
运行数据：runtime\php（PHP 运行时）、labs\（靶场源码）放在 exe 同级目录，不打进 exe
"""
a = Analysis(
    ['测试框架.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('assets', 'assets'),
        ('png', 'png'),
    ],
    hiddenimports=['guide_site', 'single_instance'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'PySide6.QtWebEngineCore',
        'PySide6.QtWebEngineWidgets',
        'PySide6.QtWebEngineQuick',
        'PySide6.QtPdf',
        'PySide6.QtPdfWidgets',
        'PySide6.QtQuick',
        'PySide6.QtQuick3D',
        'PySide6.QtCharts',
        'PySide6.QtDataVisualization',
        'PySide6.QtMultimedia',
        'PySide6.QtMultimediaWidgets',
        'PIL',
        'numpy',
        'pandas',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='靶场工具',
    icon='assets/app.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='靶场工具',
)

