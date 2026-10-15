# pyflame-html

Python CLI profiler built on `cProfile`. Prints hot-path tables in the terminal, exports JSON snapshots, diffs runs for regressions, and renders standalone HTML/SVG flamegraphs without external packages or CDNs.

## Install

```bash
pip install .
```

## Usage

Profile a script and write `profile.html`:

```bash
pyflame-html run app.py -o profile.html --top 15
```

Save a JSON snapshot for later diffing:

```bash
pyflame-html run app.py --json before.json -o before.html
pyflame-html run app.py --json after.json -o after.html
pyflame-html diff before.json after.json
```

Render an existing snapshot or profile a module:

```bash
pyflame-html render before.json -o flame.html
pyflame-html module mypkg.worker -o worker.html
```

## Programmatic API

```python
from pyflame_html import profile_callable
from pyflame_html.renderer import render_flamegraph_html

result, summary = profile_callable(my_function, arg1, arg2)
open("out.html", "w", encoding="utf-8").write(render_flamegraph_html(summary))
```

## Tests

```bash
pytest -v
```

## License

MIT
