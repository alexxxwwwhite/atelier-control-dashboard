"""Publish only the static allowlist. Never include private Site files or raw workbooks."""
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'build'
out.mkdir(exist_ok=True)
for path in out.iterdir():
    if path.is_file():path.unlink()
for name in ['index.html','app.js','real.js','source-data.js','styles.css','workspace.css','history.js','auto-update.js','plan-history.json','sync-status.json','features.js','feature-core.js','map-data.js']:
    shutil.copyfile(ROOT/'site'/name,out/name)
(out/'.nojekyll').write_text('')
shutil.copyfile(ROOT/'templates/Планы.csv',out/'plans-template.csv')

shutil.copyfile(ROOT/'templates/Связи карточек.csv',out/'product-links-template.csv')
