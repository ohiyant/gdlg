# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['gui.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets'), ('gen', 'gen'), ('misc', 'misc'), ('/Library/Frameworks/Python.framework/Versions/3.13/lib/python3.13/site-packages/stable_baselines3', 'stable_baselines3'), ('/Library/Frameworks/Python.framework/Versions/3.13/lib/python3.13/site-packages/sb3_contrib', 'sb3_contrib')],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='GDGarnet',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icon.icns'],
)
app = BUNDLE(
    exe,
    name='GDGarnet.app',
    icon='assets/icon.icns',
    bundle_identifier=None,
)
