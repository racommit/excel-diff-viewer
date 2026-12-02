# -*- mode: python ; coding: utf-8 -*-
# Build:  pyinstaller main.spec      (output: dist/ExcelCompare/)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('App/ui/assets', 'App/ui/assets'), ('samples/before.xlsx', 'samples'), ('samples/after.xlsx', 'samples'), ('docs', 'docs')],
    hiddenimports=['xlrd'],
    hookspath=[],
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'numpy', 'pandas'],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='ExcelCompare', debug=False,
          strip=False, upx=False, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='ExcelCompare')
