"""Start the MiniLang workbench on a fixed port without opening a browser."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from minilang.web import serve  # noqa: E402

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
serve(port=port, open_browser=False)