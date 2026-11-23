"""Disassemble a MiniLang MLBC container (auxiliary tool for the report).

Decodes the v1 container produced by minilang.bytecode.serialize using the
project's own deserializer, so the listing always matches the real format.
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from minilang.bytecode import Op, deserialize  # noqa: E402

OPERANDS = {
    Op.CONST: ("const", 4, "u32"),
    Op.LOAD_LOCAL: ("slot", 2, "u16"),
    Op.STORE_LOCAL: ("slot", 2, "u16"),
    Op.JUMP: ("target", 4, "u32"),
    Op.JUMP_IF_FALSE: ("target", 4, "u32"),
    Op.CALL: ("callee", 2, "u16"),
    Op.RETURN: ("has_value", 1, "u8"),
}


def main(path: str) -> None:
    program = deserialize(pathlib.Path(path).read_bytes())
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"MLBC v{program.version}: {len(program.constants)} constants, "
          f"{len(program.functions)} functions")
    for index, constant in enumerate(program.constants):
        print(f"  const[{index}] {constant.type.value:<6} {constant.value!r}")
    for fi, fn in enumerate(program.functions):
        slots = ", ".join(f"{i}:{t.value}" for i, t in enumerate(fn.local_slot_types)) or "-"
        params = ", ".join(t.value for t in fn.param_types) or "-"
        print(f"\nfunction {fi} {fn.name} -> {fn.return_type.value}  "
              f"params({params})  slots({slots})  max_stack={fn.max_operand_stack}")
        code = fn.code
        pos = 0
        while pos < len(code):
            start = pos
            op = Op(code[pos])
            pos += 1
            name, size, _ = OPERANDS.get(op, (None, 0, None))
            text = f"  {start:04d}: {op.name:<15}"
            if op is Op.CALL:
                target = int.from_bytes(code[pos:pos + 2], "little")
                argc = code[pos + 2]
                pos += 3
                callee = program.functions[target].name if target < len(program.functions) else "?"
                text += f"{callee}#{target}, argc={argc}"
            elif size and name == "const":
                value = int.from_bytes(code[pos:pos + size], "little")
                pos += size
                c = program.constants[value]
                text += f"[{value}] = {c.value!r} ({c.type.value})"
            elif size:
                value = int.from_bytes(code[pos:pos + size], "little")
                pos += size
                text += f"{value}"
            else:
                text += ""
            print(text)


if __name__ == "__main__":
    main(sys.argv[1])