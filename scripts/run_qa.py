"""Genera evidencias automáticas (reales) en reports/ desde el código actual."""
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
reports = root / 'reports'
reports.mkdir(exist_ok=True)
commands = [
    [sys.executable, '-m', 'compileall', '-q', 'app', 'tests', 'scripts'],
    [sys.executable, 'scripts/check_schema.py'],
    [sys.executable, '-m', 'pytest', '-q', '--junitxml=reports/pytest-results.xml',
     '--cov=app', '--cov-report=term-missing', '--cov-report=xml:reports/coverage.xml'],
]
steps = []
for cmd in commands:
    print('>', ' '.join(cmd), flush=True)
    process = subprocess.run(cmd, cwd=root, text=True, encoding='utf-8', errors='replace',
                             capture_output=True)
    print(process.stdout, end='')
    print(process.stderr, end='', file=sys.stderr)
    steps.append({'comando': ' '.join(cmd), 'exit_code': process.returncode})
    if process.returncode:
        break
summary = {'generado_utc': datetime.now(timezone.utc).isoformat(), 'pasos': steps,
           'ejecucion_completa': len(steps) == len(commands) and all(x['exit_code']==0 for x in steps)}
xml = reports / 'pytest-results.xml'
if xml.exists():
    r = ET.parse(xml).getroot()
    suite = r.find('testsuite') if r.tag != 'testsuite' else r
    if suite is not None:
        summary['pytest'] = {key: suite.attrib.get(key) for key in ['tests', 'failures', 'errors', 'skipped', 'time']}
(reports / 'resumen_qa.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
print('Resumen guardado en reports/resumen_qa.json')
sys.exit(0 if summary['ejecucion_completa'] else 1)
