"""Command-line interface for MiniLang."""
import argparse
from pathlib import Path
import sys
from . import compile_source
from .bytecode import serialize
from .cfg import format_ir
from .vm import execute


def _parser():
    parser=argparse.ArgumentParser(prog="minilang")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("check","compile","run"):
        p=sub.add_parser(name); p.add_argument("file",type=Path)
        p.add_argument("--no-opt",action="store_true"); p.add_argument("--dump-ast",action="store_true")
        p.add_argument("--dump-ir",action="store_true"); p.add_argument("--dump-bytecode",action="store_true")
        if name=="compile": p.add_argument("-o","--output",required=True,type=Path)
    ui=sub.add_parser("ui",help="open the local graphical workbench")
    ui.add_argument("--port",type=int,default=8765)
    return parser


def main(argv=None):
    args=_parser().parse_args(argv)
    if args.command=="ui":
        from .web import serve
        if not 0 <= args.port <= 65535:
            raise SystemExit("minilang ui: --port must be between 0 and 65535")
        serve(port=args.port,open_browser=True)
        return 0
    try: source=args.file.read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: E_IO: {e}",file=sys.stderr); return 1
    result=compile_source(source,str(args.file),optimize=not args.no_opt)
    if result.diagnostics:
        for d in result.diagnostics: print(d,file=sys.stderr)
        return 1
    if args.dump_ast: print(result.ast)
    if args.dump_ir: print(result.ir_text)
    if args.dump_bytecode and result.bytecode:
        for i,fn in enumerate(result.bytecode.functions): print(f"function {i} {fn.name}: {fn.code.hex(' ')}")
    if args.command=="compile":
        try: args.output.write_bytes(serialize(result.bytecode))
        except (OSError,ValueError) as e:
            print(f"error: E_OUTPUT: {e}",file=sys.stderr); return 1
        return 0
    if args.command=="run":
        run=execute(result.bytecode,output=sys.stdout)
        if run.runtime_diagnostic:
            d=run.runtime_diagnostic
            print(f"runtime error {d.code} in {d.function}@{d.offset}: {d.message}",file=sys.stderr)
            return 1
        return run.exit_code
    return 0


if __name__=="__main__": raise SystemExit(main())
