# Run via scripts/build.ps1
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata
datas=[('assets/character/ronnie.png','assets/character'),('THIRD_PARTY_NOTICES.md','.'),('LICENSE','.'),('docs/DEPENDENCIES.md','docs')]
binaries=[]
datas.append(('licenses','licenses'))
hidden=['win32timezone','win32cred','pyautogui._pyautogui_win','comtypes.stream','comtypes.persist','comtypes.typeinfo']
datas.append(('.venv/Lib/site-packages/piper_tts/espeak-ng-data','piper_tts/espeak-ng-data'))
hidden+=['piper_tts.espeakbridge','piper_tts.phonemize_espeak']
for module in ('faster_whisper','ctranslate2','onnxruntime','tokenizers','av'):
    data,libs,imports=collect_all(module)
    datas+=data
    binaries+=libs
    hidden+=imports
for module in ('pywinauto','comtypes.client'):
    hidden+=collect_submodules(module,filter=lambda n:'.tests' not in n)
for name in ('faster-whisper','huggingface-hub','tokenizers','google-auth'):
    datas+=copy_metadata(name)
a=Analysis(['launch.py'],pathex=['.'],binaries=binaries,datas=datas,hiddenimports=hidden,
    excludes=['pytest','tkinter','IPython','torch','PySide6.QtQml','PySide6.QtQuick','PySide6.QtWebEngineCore'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='Ronnie',icon='assets/character/ronnie.ico',console=False,upx=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='Ronnie')
