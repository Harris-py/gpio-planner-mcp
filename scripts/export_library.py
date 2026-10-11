"""Export the installed registry as readable JSON and a standalone searchable catalog."""

import json
from pathlib import Path

from gpio_mcp.catalog import BOARDS, COMPONENTS, REFERENCE_BOARDS, REFERENCE_COMPONENTS
from gpio_mcp.library import LIBRARY_VERSION, search_library


def main():
    root = Path(__file__).resolve().parents[1] / "library"
    root.mkdir(exist_ok=True)
    boards = BOARDS | REFERENCE_BOARDS
    components = COMPONENTS | REFERENCE_COMPONENTS
    for name, data in (("boards", boards), ("components", components)):
        (root / f"{name}.json").write_text(
            json.dumps({"library_version": LIBRARY_VERSION, "entries": data}, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    manifest = {
        "library_version": LIBRARY_VERSION,
        "counts": search_library()["counts"],
        "reference_policy": "Reference entries cannot generate wiring, firmware or simulation.",
        "source": "Reviewed built-in profiles and packaged reference metadata; no runtime web ingestion.",
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    entries = [
        {**value, "id": key, "entry_type": kind}
        for kind, registry in (("board", boards), ("component", components))
        for key, value in registry.items()
    ]
    template = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sensor and board library</title>
<style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui;color:#17283e;background:#f4f7fb}
main{max-width:1250px;margin:36px auto;padding:0 24px}h1{font-size:32px;margin-bottom:8px}
.lead{color:#526278}nav{display:flex;gap:10px;flex-wrap:wrap;margin:24px 0}
input,select{padding:12px;border:1px solid #bcc7d4;border-radius:8px;font:inherit}
input{flex:1;min-width:220px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}
article{background:white;border:1px solid #d9e1ea;border-radius:12px;padding:20px;overflow:hidden}
h2{font-size:20px;margin:12px 0 6px}code{font-size:12px;overflow-wrap:anywhere}
.badge{display:inline-block;font-size:12px;padding:5px 8px;border-radius:5px;background:#e8edf4}
.ready{background:#d8f3e5;color:#165a38}.facts{line-height:1.6;color:#43536a}
a{color:#2357a4}pre{font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere}
details{margin-top:16px}#count{margin-bottom:18px;color:#526278}footer{padding:28px 0;color:#526278}
</style>
<main><h1>Sensor &amp; board library</h1>
<p class="lead">__COMPONENTS__ sensor/component entries and __BOARDS__ boards.
__READY_COMPONENTS__ components and __READY_BOARDS__ boards support automatic planning.</p>
<p>Browse electrical contracts, supported interfaces, GPIO restrictions and documentation.
Reference entries show what still needs integration.</p>
<nav aria-label="Library filters">
<input id="q" aria-label="Search library" placeholder="Search sensors, boards or interfaces">
<select id="type" aria-label="Entry type"><option value="">All hardware</option>
<option value="component">Sensors / components</option><option value="board">Boards</option></select>
<select id="category" aria-label="Category"><option value="">All categories</option></select>
<select id="support" aria-label="Support"><option value="">All entries</option>
<option value="ready">Ready for planning</option><option value="reference">Reference entries</option></select>
</nav><div id="count" aria-live="polite"></div><div class="grid" id="cards"></div>
<footer>Library version 1.0.0 · Local catalog ·
<a href="boards.json">Board JSON</a> · <a href="components.json">Component JSON</a> ·
<a href="../docs/LIBRARY.md">Integration guide</a></footer></main>
<script id="catalog" type="application/json">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById('catalog').textContent);
const byId=id=>document.getElementById(id);
const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;',
  '>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
for(const category of [...new Set(data.map(e=>e.category))].sort()){
  const option=document.createElement('option');option.value=category;option.textContent=category;
  byId('category').appendChild(option);
}
function render(){
const tokens=byId('q').value.toLowerCase().trim().split(/\\s+/).filter(Boolean);
 const list=data.filter(e=>{
  const text=[e.id,e.name,e.category,e.family,...e.interface].join(' ').toLowerCase();
  return tokens.every(t=>text.includes(t))&&(!byId('type').value||e.entry_type===byId('type').value)&&
   (!byId('category').value||e.category===byId('category').value)&&
   (!byId('support').value||(byId('support').value==='ready')===e.supported);
 }).sort((a,b)=>Number(b.supported)-Number(a.supported)||a.name.localeCompare(b.name));
 byId('count').textContent=`${list.length} matching entries`;
 byId('cards').innerHTML=list.map(e=>{
  const supply=e.logic_v?`${e.logic_v} V logic`:
   e.supply_range_v?`${e.supply_range_v.join('–')} V qualified module`:
   e.supported?'Supply follows board GPIO domain':'Electrical profile needs review';
  const extra=e.entry_type==='board'&&e.pins?`${e.pins.length} exposed GPIOs`:
   e.addresses?`I2C addresses: ${e.addresses.map(v=>'0x'+v.toString(16)).join(', ')}`:'';
  const current=e.max_current_ma?`${e.max_current_ma} mA module budget`:
   e.gpio_limit_ma?`${e.gpio_limit_ma} mA GPIO current policy`:
   e.supported?'Current is checked during planning':'Current limit needs review';
  const links=e.sources.map((url,i)=>
   `<a href="${escape(url)}" target="_blank" rel="noopener">Source ${i+1}</a>`);
  return `<article><span class="badge ${e.supported?'ready':''}">
   ${e.supported?'Ready for planning':'Reference entry'}</span>
   <h2>${escape(e.name)}</h2><code>${escape(e.id)}</code>
   <p class="facts">${escape(e.category)} · ${escape(e.interface.join(' / '))}<br>${escape(supply)}<br>
   ${escape(extra)}${e.entry_type==='component'?'<br>'+escape(current):''}</p>
   <p>${links.join(' · ')}</p><details><summary>Complete profile and assumptions</summary>
   <pre>${escape(JSON.stringify(e,null,2))}</pre></details></article>`;
 }).join('');
}
for(const id of ['q','type','category','support'])byId(id).addEventListener('input',render);
render();
</script></html>"""
    payload = json.dumps(entries, ensure_ascii=True).replace("<", "\\u003c")
    template = template.replace("__COMPONENTS__", str(len(components)))
    template = template.replace("__BOARDS__", str(len(boards)))
    template = template.replace("__READY_COMPONENTS__", str(len(COMPONENTS)))
    template = template.replace("__READY_BOARDS__", str(len(BOARDS)))
    (root / "index.html").write_text(template.replace("__DATA__", payload), encoding="utf-8")
    print(f"Exported {len(components)} components and {len(boards)} boards to {root}")


if __name__ == "__main__":
    main()
