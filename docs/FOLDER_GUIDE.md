# Clear folder structure

```text
SND_Save_Studio_v3.4/
│  00_READ_ME_FIRST.txt         ← Start here
│  SETUP_WINDOWS.cmd            ← Double-click ONCE for Python environment
│  RUN_EDITOR.cmd               ← Double-click to run after setup
│  BUILD_WINDOWS_PORTABLE.cmd   ← Create fastest portable Windows app
│  BUILD_WINDOWS_ONE_EXE.cmd    ← Optional convenience EXE
│  requirements.txt             ← Python runtime dependency
│  requirements-build.txt       ← Windows packaging dependency
│  launch_snd.py                ← Entry point for EXE builds
│
├─ save_editor/                ← Real program source
│  ├─ app.py                   ← Graphical interface
│  ├─ core/                    ← Save parsing, encryption and write safety
│  ├─ ui/                      ← Interface workspaces
│  └─ data/                    ← Static reference tables and ORIGINAL icons/art
│     └─ ui/
│        ├─ hero_art.png
│        └─ icons/              ← Small original icons
├─ assets/                     ← Program icon for Windows packaging
├─ docs/                       ← User and developer instructions
├─ tests/                      ← Automated checks
└─ tools/                      ← Diagnostics and release hygiene tools
```

**Not part of this package:** user save files, backups, game assets, compiled executables, third-party installers or nested archives.

After setup/build you will see `.venv/`, `.build_env/`, `build/` or `dist/`; they are generated on your own PC and are not shipped in the source ZIP.
