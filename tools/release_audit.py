"""Quick public-release hygiene audit. Not an antivirus or a license audit."""
from __future__ import annotations
from pathlib import Path
import sys

def inspect(root:Path)->list[str]:
    problems=[]
    for path in root.rglob('*'):
        if not path.is_file():continue
        parts=set(path.relative_to(root).parts)
        if parts & {'.venv','.build_env','dist','build','__pycache__'}:continue
        n=path.name.lower()
        if path.suffix.lower() in {'.sav','.exe','.dll','.pyd','.zip','.7z','.rar','.pyc'}:
            problems.append(f'Potential release contaminant: {path.relative_to(root)}')
        if any(s in n for s in ('user_save','private_sample','systemdata.sav','slotdata00.sav')):
            problems.append(f'Potential private data: {path.relative_to(root)}')
    return problems

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    problems=inspect(root)
    if problems:
        print('FAILED hygiene audit:\n'+'\n'.join(problems));sys.exit(1)
    print('PASS: no user saves, executables or nested archives found in source tree.')
    print('NOTE: This is not a malware scan or legal/licensing review.')
