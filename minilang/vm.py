"""Verified bytecode virtual machine with explicit recursive call frames."""
from dataclasses import dataclass
from typing import TextIO
from .bytecode import BytecodeProgram, Op
from .typesys import Type
from .verifier import verify


@dataclass(frozen=True, slots=True)
class RuntimeDiagnostic:
    code: str
    message: str
    function: str
    offset: int
    source_location: str | None = None
    source_location_available: bool = False


@dataclass(frozen=True, slots=True)
class RunResult:
    exit_code: int
    output: str
    runtime_diagnostic: RuntimeDiagnostic | None = None


@dataclass
class _Frame:
    function: int
    ip: int
    base: int
    locals: list[object]


MASK=(1<<64)-1
def wrap(value:int)->int:
    value &= MASK
    return value-(1<<64) if value>>(63) else value
def trunc_div(a:int,b:int)->int:
    if b==0: raise ZeroDivisionError("division by zero")
    if a==-(1<<63) and b==-1: raise OverflowError("signed division overflow")
    q=abs(a)//abs(b)
    return -q if (a<0) != (b<0) else q
def trunc_rem(a:int,b:int)->int:
    if b==0: raise ZeroDivisionError("remainder by zero")
    if a==-(1<<63) and b==-1: return 0
    q=trunc_div(a,b)
    return a-q*b


def execute(program:BytecodeProgram,entry="main",output:TextIO|None=None,step_limit=10_000_000)->RunResult:
    checked=verify(program)
    if not checked.valid: return RunResult(1,"",RuntimeDiagnostic("E_INVALID_BYTECODE","; ".join(checked.errors),"<loader>",0))
    names={f.name:i for i,f in enumerate(program.functions)}
    if entry not in names: return RunResult(1,"",RuntimeDiagnostic("E_ENTRY_POINT",f"entry function '{entry}' not found",entry,0))
    out=[]; stack=[]; frames=[]; steps=0
    def fmt(v): return "true" if v is True else "false" if v is False else str(v)
    def push_frame(index,args,base):
        f=program.functions[index]; loc=[None]*len(f.local_slot_types)
        for i,v in enumerate(args): loc[i]=v
        frames.append(_Frame(index,0,base,loc))
    main_index=names[entry]; push_frame(main_index,[],0)
    result_code=0
    while frames:
        fr=frames[-1]; fn=program.functions[fr.function]; start=fr.ip
        if steps>=step_limit: return RunResult(1,"".join(out),RuntimeDiagnostic("E_STEP_LIMIT","instruction limit exceeded",fn.name,start))
        steps+=1
        try:
            op=Op(fn.code[fr.ip]); fr.ip+=1
            def take(n):
                if fr.ip+n>len(fn.code): raise RuntimeError("truncated instruction")
                b=fn.code[fr.ip:fr.ip+n]; fr.ip+=n; return b
            def pop():
                if not stack: raise RuntimeError("operand stack underflow")
                return stack.pop()
            if op is Op.CONST:
                idx=int.from_bytes(take(4),"little"); stack.append(program.constants[idx].value)
            elif op is Op.LOAD_LOCAL:
                slot=int.from_bytes(take(2),"little"); v=fr.locals[slot]
                if v is None: raise RuntimeError("read of uninitialized local")
                stack.append(v)
            elif op is Op.STORE_LOCAL:
                slot=int.from_bytes(take(2),"little"); fr.locals[slot]=pop()
            elif op is Op.POP: pop()
            elif op is Op.DUP:
                if not stack: raise RuntimeError("operand stack underflow")
                stack.append(stack[-1])
            elif op is Op.NEG: stack.append(wrap(-pop()))
            elif op is Op.NOT: stack.append(not pop())
            elif op in (Op.ADD,Op.SUB,Op.MUL,Op.DIV,Op.MOD,Op.EQ,Op.NE,Op.LT,Op.LE,Op.GT,Op.GE):
                b=pop(); a=pop()
                if op is Op.ADD: v=wrap(a+b)
                elif op is Op.SUB: v=wrap(a-b)
                elif op is Op.MUL: v=wrap(a*b)
                elif op is Op.DIV: v=trunc_div(a,b)
                elif op is Op.MOD: v=trunc_rem(a,b)
                elif op is Op.EQ: v=a==b
                elif op is Op.NE: v=a!=b
                elif op is Op.LT: v=a<b
                elif op is Op.LE: v=a<=b
                elif op is Op.GT: v=a>b
                else: v=a>=b
                stack.append(v)
            elif op is Op.JUMP: fr.ip=int.from_bytes(take(4),"little")
            elif op is Op.JUMP_IF_FALSE:
                target=int.from_bytes(take(4),"little")
                if not pop(): fr.ip=target
            elif op is Op.CALL:
                target=int.from_bytes(take(2),"little"); argc=take(1)[0]
                args=[pop() for _ in range(argc)][::-1]; base=len(stack); push_frame(target,args,base)
            elif op is Op.PRINT:
                text=fmt(pop())+"\n"; out.append(text)
                if output is not None: output.write(text)
            elif op is Op.RETURN:
                has=take(1)[0]; value=pop() if has else None
                if len(stack)!=fr.base: raise RuntimeError("stray values at function return")
                frames.pop()
                if frames:
                    if has: stack.append(value)
                else: result_code=value if has else 0
            if fr in frames and fr.ip>len(fn.code): raise RuntimeError("instruction pointer outside function")
        except ZeroDivisionError as e:
            return RunResult(1,"".join(out),RuntimeDiagnostic("E_DIV_ZERO",str(e),fn.name,start))
        except OverflowError as e:
            return RunResult(1,"".join(out),RuntimeDiagnostic("E_ARITH_OVERFLOW",str(e),fn.name,start))
        except (IndexError,ValueError,RuntimeError) as e:
            return RunResult(1,"".join(out),RuntimeDiagnostic("E_RUNTIME",str(e),fn.name,start))
    # Preserve the language-level main result; the CLI/host process boundary maps it.
    return RunResult(int(result_code),"".join(out))


def run_bytecode(program:BytecodeProgram,*,output:TextIO,step_limit=10_000_000)->RunResult:
    return execute(program,output=output,step_limit=step_limit)
