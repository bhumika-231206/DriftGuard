"""Exercise the generated dashboard in a real headless Chrome browser."""
import shutil
import subprocess
import tempfile
from pathlib import Path

chrome=shutil.which("google-chrome") or shutil.which("chromium")
if not chrome:
    raise SystemExit("Chrome/Chromium required for browser smoke test")
page=Path("examples/dashboard.html").read_text()
harness="""<script>
const check=()=>{const b=document.getElementById('batch');
if(b.options.length!==5 || !document.getElementById('cards').textContent.includes('CLEAR')) throw Error('initial render');
b.value='2';b.dispatchEvent(new Event('change'));
if(!document.getElementById('alerts').textContent.includes('performance')) throw Error('batch selector');
const f=document.getElementById('filter');f.value='signal_a';f.dispatchEvent(new Event('input'));
if(document.querySelectorAll('#features tr').length!==1)throw Error('filter');
document.body.dataset.smoke='passed';};check();
</script>"""
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/"check.html"
    path.write_text(page.replace("</html>",harness+"</html>"))
    result=subprocess.run([chrome,"--headless","--no-sandbox","--disable-gpu","--dump-dom",path.as_uri()],
                          capture_output=True,text=True,timeout=30,check=True)
    assert 'data-smoke="passed"' in result.stdout, result.stderr
print("Dashboard browser smoke test passed")

advanced=Path("examples/advanced/dashboard.html").read_text()
check_advanced="""<script>
const b=document.getElementById('batch');
if(b.options.length!==8 || document.getElementById('advanced').hidden)throw Error('advanced render');
if(!document.getElementById('uncertainty').textContent.includes('estimated'))throw Error('uncertainty');
if(!document.getElementById('groups').textContent.includes('median'))throw Error('groups');
b.value='3';b.dispatchEvent(new Event('change'));
if(!document.getElementById('uncertainty').textContent.includes('insufficient'))throw Error('limited evidence');
document.body.dataset.advancedSmoke='passed';
</script>"""
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/"advanced.html"
    path.write_text(advanced.replace("</html>",check_advanced+"</html>"))
    result=subprocess.run([chrome,"--headless","--no-sandbox","--disable-gpu","--dump-dom",path.as_uri()],
                         capture_output=True,text=True,timeout=30,check=True)
    assert 'data-advanced-smoke="passed"' in result.stdout,result.stderr
print("Advanced dashboard browser smoke test passed")
