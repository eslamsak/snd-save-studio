"""Quick release hygiene check; not an antivirus or licensing audit."""
from pathlib import Path
import os
import sys

SKIP_DIRS = {'.git','.venv','.build_env','dist','build','__pycache__','.pytest_cache'}
BLOCKED_SUFFIXES = {'.sav','.exe','.dll','.pyd','.zip','.7z','.rar','.pyc'}
PRIVATE_MARKERS = ('user_save','private_sample','systemdata.sav','slotdata00.sav','snd_private_comparison','community_save_parameter_audit')

def inspect(root: Path) -> list[str]:
    problems=[]
    for directory,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            p=Path(directory)/name; relative=p.relative_to(root); n=name.lower()
            if p.suffix.lower() in BLOCKED_SUFFIXES:
                problems.append(f'Potential release contaminant: {relative}')
            if any(s in n for s in PRIVATE_MARKERS):
                problems.append(f'Potential private data: {relative}')
    return problems

if __name__=='__main__':
    problems=inspect(Path(__file__).resolve().parents[1])
    if problems:
        print('FAILED hygiene audit:\n'+'\n'.join(problems));sys.exit(1)
    print('PASS: no user saves, executables or nested archives found in source tree.')
    print('NOTE: This is not a malware scan or legal/licensing review.')
