# -*- coding: utf-8 -*-
"""Manage code-named per-(model, checkpoint) working directories for the cloud handoff runs.

Layout:
  E:\\PWVault-Work\\w001 .. w081   opaque cell directories (model-major, ctx 4K..200K)
  E:\\PW                          junction to the currently active cell directory
  E:\\ReportLLM\\logs\\new_runs\\workspace_map.json  admin-only mapping (never inside E:\\PW)
"""
import argparse, json, shutil, subprocess, time
from pathlib import Path

BASE = Path(r'E:\ReportLLM')
ROOT = Path(r'E:\PWVault-Work')
LINK = Path(r'E:\PW')
CTX_ROOT = BASE / 'contexts_c0'
ACL_SCRIPT = BASE / 'scripts' / 'diagnose-windows-sandbox-acl.ps1'
MAP_FILE = BASE / 'logs' / 'new_runs' / 'workspace_map.json'

MODELS = [
    ('qwen4max', 'ws01'),
    ('qwen3.8flash', 'ws02'),
    ('minimax-m4', 'ws03'),
    ('kimi-k3.1-pro', 'ws04'),
    ('kimi-k3', 'ws05'),
    ('deepseek-v4.1-flash', 'ws06'),
    ('mimo-v2.6-pro', 'ws07'),
    ('mimo-v2.6-flash', 'ws08'),
    ('glm-5.3', 'ws09'),
]
MODEL_TO_CODE = {m: c for m, c in MODELS}
CTX_LEVELS = ['4K', '8K', '16K', '32K', '64K', '96K', '128K', '160K', '200K']
CELLS = {}
CODE_TO_CELL = {}
for _mi, (_model, _mcode) in enumerate(MODELS):
    for _ci, _ctx in enumerate(CTX_LEVELS):
        _code = f'w{_mi * len(CTX_LEVELS) + _ci + 1:03d}'
        CELLS[(_model, _ctx)] = _code
        CODE_TO_CELL[_code] = (_model, _ctx)


def acl_repair(path, allow_root=None):
    rr = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ACL_SCRIPT),
                         '-Path', str(path), '-AllowRoot', str(allow_root or ROOT), '-Out', str(BASE / 'logs' / 'acl-repair')],
                        capture_output=True, encoding='utf-8', errors='replace', timeout=180)
    return rr.returncode


def write_map(active_code=None, states=None):
    states = states or {}
    models_obj = {}
    for model, mcode in MODELS:
        models_obj[model] = {
            'model_code': mcode,
            'cells': {ctx: {'code': CELLS[(model, ctx)], 'workspace': str(ROOT / CELLS[(model, ctx)])}
                      for ctx in CTX_LEVELS}
        }
    cells_obj = {}
    for code, (model, ctx) in CODE_TO_CELL.items():
        cells_obj[code] = {'model': model, 'ctx': ctx, 'workspace': str(ROOT / code),
                           'state': states.get(code, 'clean')}
    active = None
    if active_code:
        model, ctx = CODE_TO_CELL[active_code]
        active = {'code': active_code, 'model': model, 'ctx': ctx, 'workspace': str(ROOT / active_code),
                  'link': str(LINK)}
    obj = {
        'updated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'root': str(ROOT),
        'link': str(LINK),
        'models': models_obj,
        'cells': cells_obj,
        'active': active,
    }
    MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    MAP_FILE.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def reset_cell(model, ctx, repair=True):
    if (model, ctx) not in CELLS:
        raise ValueError(f'unknown model/ctx: {model}/{ctx}')
    code = CELLS[(model, ctx)]
    src = CTX_ROOT / f'ctx_{ctx.lower()}' / 'workspace'
    if not src.exists():
        raise FileNotFoundError(src)
    dst = ROOT / code
    ROOT.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    if repair:
        acl_repair(dst)
    return code, dst


def remove_active():
    if LINK.exists() or LINK.is_symlink():
        # junction can be removed with rmdir; a real directory falls back to rmtree
        subprocess.run(['cmd', '/c', 'rmdir', str(LINK)], capture_output=True, encoding='mbcs', errors='replace')
        if LINK.exists():
            shutil.rmtree(LINK)


def activate_cell(model, ctx, reset=True):
    code = CELLS[(model, ctx)]
    src = ROOT / code
    if reset or not src.exists():
        reset_cell(model, ctx)
    remove_active()
    # E:\PW must be a real directory (not a junction) because dsh canonicalizes cwd
    shutil.copytree(src, LINK)
    acl_repair(LINK, allow_root=LINK)
    write_map(active_code=code)
    return LINK


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p_prep = sub.add_parser('prepare')
    p_prep.add_argument('--model', default=None)
    p_prep.add_argument('--ctx', default=None)
    p_prep.add_argument('--all', action='store_true')
    p_prep.add_argument('--cleanup-old', action='store_true')
    p_act = sub.add_parser('activate')
    p_act.add_argument('--model', required=True)
    p_act.add_argument('--ctx', required=True)
    args = ap.parse_args()
    if args.cmd == 'prepare':
        if args.cleanup_old:
            # remove old 200K per-model dirs (ws01..ws09) after dropping the junction
            try:
                remove_active()
            except Exception:
                pass
            for _, mc in MODELS:
                d = ROOT / mc
                if d.exists():
                    shutil.rmtree(d)
        tasks = []
        if args.all or (args.model is None and args.ctx is None):
            tasks = [(m, c) for m, _ in MODELS for c in CTX_LEVELS]
        elif args.model and args.ctx:
            tasks = [(args.model, args.ctx)]
        elif args.model:
            tasks = [(args.model, c) for c in CTX_LEVELS]
        elif args.ctx:
            tasks = [(m, args.ctx) for m, _ in MODELS]
        for i, (m, c) in enumerate(tasks, 1):
            code, dst = reset_cell(m, c)
            print(f'[{i}/{len(tasks)}] prepared {m} {c} -> {code}', flush=True)
    elif args.cmd == 'activate':
        dst = activate_cell(args.model, args.ctx)
        print('activated', args.model, args.ctx, '->', LINK, '->', dst)

if __name__ == '__main__':
    main()
