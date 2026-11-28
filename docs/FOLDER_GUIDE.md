# Folder structure (experimental beta)

```text
SND_Save_Studio_v3.4/
│  START_EDITOR.cmd              <- Double-click to start (offers first-run setup)
│  RUN_EDITOR.cmd                <- Alternative shortcut to START_EDITOR
│  SETUP_WINDOWS.cmd             <- Installs Python dependencies locally
│  BUILD_WINDOWS_PORTABLE.cmd    <- Optional folder-based Windows EXE build
│  BUILD_WINDOWS_ONE_EXE.cmd     <- Optional one-file EXE build
│  requirements.txt             <- Editor's Python dependency
│  requirements-build.txt       <- Optional Windows build dependency
│  launch_snd.py                <- Entry point used for EXE builds
│
├─ save_editor/                  <- Real Python application
│  ├─ app.py                     <- Graphical editor
│  ├─ core/                      <- Parsing, encryption and save safety
│  ├─ ui/                        <- Editor workspaces
│  └─ data/ui/                   <- Original app art and small icons
├─ assets/                       <- Windows app icon
├─ docs/                         <- Install, limitations and safety documentation
├─ tests/                        <- Automated tests
├─ tools/                        <- Developer inspection tools
└─ .github/workflows/            <- Manual unsigned Windows build action
```

The app has **not** been fully tested against all save/game versions. Original game save files and prebuilt EXEs are **not included**. Any `.venv/`, `.build_env/`, `dist/` or `build/` folders are generated locally when needed.
