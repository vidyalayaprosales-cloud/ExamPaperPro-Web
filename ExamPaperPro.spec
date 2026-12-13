# -*- mode: python ; coding: utf-8 -*-
# Build:  python -m PyInstaller --noconfirm --clean ExamPaperPro.spec
# Sirf code bundle hota hai. exampaper.env, database, users, key ek bhi nahi (wo school ke PC par pehli baar banenge).
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("docx")          # python-docx ka default template (Word export ke liye)

a = Analysis(
    ["launcher.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=["paper_app", "exam_paper", "auto_paper", "paper_export", "paper_auth",
                   "krutidev", "paper_license", "paper_admin", "paper_promo", "license_pub", "cryptography",
                   "paper_wait", "paper_pwa", "account_db",
                   "cryptography.hazmat.primitives.asymmetric.ed25519", "docx", "lxml", "lxml.etree", "PIL", "PIL.Image", "PIL.ImageOps"],
    excludes=["matplotlib", "numpy", "pandas", "scipy", "IPython", "pytest", "setuptools"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ExamPaperPro",
          console=False, icon="ExamPaperPro.ico", upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ExamPaperPro", upx=False)
