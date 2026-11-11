"""Public compilation and execution API."""
from dataclasses import dataclass
from . import ast_nodes as A
from .bytecode import BytecodeError, BytecodeLimitError, BytecodeProgram, assemble
from .diagnostics import Diagnostic
from .lexer import lex
from .lowering import lower
from .parser import parse
from .sema import TypedProgram, analyze
from .tac import ModuleIR
from .source import SourceMap


@dataclass(frozen=True, slots=True)
class CompilationResult:
    bytecode: BytecodeProgram | None
    diagnostics: tuple[Diagnostic,...]
    ast: A.Program | None = None
    typed_program: TypedProgram | None = None
    ir: ModuleIR | None = None
    ir_text: str | None = None


def compile_source(source:str,filename:str="<memory>",*,optimize:bool=True)->CompilationResult:
    lexed=lex(source,filename)
    if lexed.diagnostics: return CompilationResult(None,lexed.diagnostics)
    parsed=parse(lexed.tokens)
    if parsed.diagnostics: return CompilationResult(None,tuple(_filename(d,filename) for d in parsed.diagnostics))
    sem=analyze(parsed.program,source_map=SourceMap(filename,source))
    if sem.diagnostics: return CompilationResult(None,tuple(_filename(d,filename) for d in sem.diagnostics),parsed.program)
    module=lower(sem.typed_program)
    if optimize:
        from .optimize import run
        module=run(module)
    from .cfg import format_ir
    try:
        bc=assemble(module)
    except BytecodeLimitError as error:
        diagnostic=Diagnostic("error","E_BYTECODE_LIMIT",str(error),None,filename=filename)
        return CompilationResult(None,(diagnostic,),parsed.program,sem.typed_program,module,format_ir(module))
    except BytecodeError as error:
        diagnostic=Diagnostic("error","E_BYTECODE_INTERNAL",str(error),None,filename=filename)
        return CompilationResult(None,(diagnostic,),parsed.program,sem.typed_program,module,format_ir(module))
    return CompilationResult(bc,(),parsed.program,sem.typed_program,module,format_ir(module))


def _filename(diagnostic,filename):
    from dataclasses import replace
    return replace(diagnostic,filename=filename)
