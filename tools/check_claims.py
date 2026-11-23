"""Verify the quantitative claims used in the report."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from minilang.tokens import TokenKind  # noqa: E402
from minilang.lexer import KEYWORDS  # noqa: E402
from minilang.bytecode import Op  # noqa: E402

print("TokenKind values:", len(list(TokenKind)))
print("keywords:", len(KEYWORDS))
print("opcodes:", len(list(Op)))

import re

text = "\n".join(p.read_text(encoding="utf-8") for p in Path("minilang").glob("*.py"))
codes = sorted(set(re.findall(r'"(E_[A-Z_]+)"', text)))
print("diagnostic codes in minilang/*.py:", len(codes))
print(codes)

sema_codes = sorted(set(re.findall(r'"(E_[A-Z_]+)"', Path("minilang/sema.py").read_text(encoding="utf-8"))))
print("sema codes:", len(sema_codes), sema_codes)

total = 0
for path in sorted(Path("minilang").glob("*.py")):
    total += len(path.read_text(encoding="utf-8").splitlines())
print("total lines minilang/*.py:", total)
core = total - len(Path("minilang/web.py").read_text(encoding="utf-8").splitlines()) - len(
    Path("minilang/cli.py").read_text(encoding="utf-8").splitlines())
print("lines without web.py and cli.py:", core)