# PyInstaller spec for the dependency-free desktop shell.
from PyInstaller.utils.hooks import collect_submodules
block_cipher = None
a = Analysis(['desktop/browser.py'], pathex=['.'], hiddenimports=[], datas=[], binaries=[])
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='MiniBrowser', console=False)
