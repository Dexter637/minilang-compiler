"""Structural and typed abstract interpreter for bytecode v1."""
from dataclasses import dataclass
from collections import deque
import struct
from .bytecode import BytecodeFunction, BytecodeProgram, Constant, Op
from .typesys import Type


@dataclass(frozen=True, slots=True)
class VerificationResult:
    valid: bool
    errors: tuple[str,...]
    max_stacks: tuple[int,...]


OPERANDS={Op.CONST:4,Op.LOAD_LOCAL:2,Op.STORE_LOCAL:2,Op.JUMP:4,Op.JUMP_IF_FALSE:4,Op.CALL:3,Op.RETURN:1}


def verify(program:BytecodeProgram)->VerificationResult:
    errors=[]; observed=[]
    if not isinstance(program,BytecodeProgram):
        return VerificationResult(False,("invalid bytecode program model",),())
    if not isinstance(program.constants,tuple) or not isinstance(program.functions,tuple):
        return VerificationResult(False,("program constants and functions must be tuples",),())
    if type(program.version) is not int or program.version!=1:
        errors.append("unsupported bytecode version")
    for index,c in enumerate(program.constants):
        if not isinstance(c,Constant):
            errors.append(f"constant {index}: invalid constant record")
            continue
        if not isinstance(c.type,Type):
            errors.append(f"constant {index}: invalid constant type")
            continue
        if c.type is Type.INT and (type(c.value) is not int or not -(1<<63)<=c.value<(1<<63)):
            errors.append(f"constant {index}: invalid signed i64")
        elif c.type is Type.BOOL and type(c.value) is not bool:
            errors.append(f"constant {index}: invalid bool")
        elif c.type is Type.STRING:
            if not isinstance(c.value,str): errors.append(f"constant {index}: invalid string")
            else:
                try: c.value.encode("utf-8","strict")
                except UnicodeEncodeError: errors.append(f"constant {index}: invalid UTF-8 string")
        elif c.type is Type.VOID:
            errors.append(f"constant {index}: invalid constant type")
    string_constants={c.value for c in program.constants
                      if isinstance(c,Constant) and c.type is Type.STRING and isinstance(c.value,str)}
    for index,f in enumerate(program.functions):
        if not isinstance(f,BytecodeFunction):
            errors.append(f"function {index}: invalid function record")
            continue
        if not isinstance(f.name,str): errors.append(f"function {index}: invalid function name")
        else:
            try: f.name.encode("utf-8","strict")
            except UnicodeEncodeError: errors.append(f"function {index}: invalid UTF-8 name")
            if f.name not in string_constants:
                errors.append(f"function {index}: function name missing from string constants")
        if not isinstance(f.return_type,Type): errors.append(f"{f.name}: invalid return type")
        if not isinstance(f.param_types,tuple) or not isinstance(f.local_slot_types,tuple):
            errors.append(f"{f.name}: parameter and local types must be tuples")
        elif any(not isinstance(t,Type) for t in f.param_types+f.local_slot_types):
            errors.append(f"{f.name}: invalid parameter/local type")
        if not isinstance(f.code,bytes): errors.append(f"{f.name}: function code must be bytes")
        if type(f.max_operand_stack) is not int or not 0<=f.max_operand_stack<=65535:
            errors.append(f"{f.name}: invalid declared stack maximum")
    if errors:
        return VerificationResult(False,tuple(errors),tuple(0 for _ in program.functions))
    if len(program.functions)>65535: errors.append("function count limit exceeded")
    names={}
    for i,f in enumerate(program.functions):
        if f.name in names: errors.append(f"duplicate function name {f.name}")
        names[f.name]=i
    if "main" not in names: errors.append("missing main entry function")
    elif program.functions[names["main"]].param_types or program.functions[names["main"]].return_type not in (Type.INT,Type.VOID): errors.append("invalid main signature")
    decodings=[]
    for ci,c in enumerate(program.constants):
        if c.type is Type.INT and (type(c.value) is not int or not -(1<<63)<=c.value<(1<<63)):
            errors.append(f"constant {ci}: invalid signed i64")
        elif c.type is Type.BOOL and type(c.value) is not bool:
            errors.append(f"constant {ci}: invalid bool")
        elif c.type is Type.STRING and not isinstance(c.value,str):
            errors.append(f"constant {ci}: invalid string")
        elif c.type is Type.VOID or not isinstance(c.type,Type):
            errors.append(f"constant {ci}: invalid constant type")
    for fi,f in enumerate(program.functions):
        if len(f.param_types)>255 or len(f.local_slot_types)>65535: errors.append(f"{f.name}: metadata limit exceeded")
        if any(not isinstance(t,Type) or t is Type.VOID for t in f.param_types+f.local_slot_types): errors.append(f"{f.name}: invalid parameter/local type")
        if not isinstance(f.return_type,Type): errors.append(f"{f.name}: invalid return type")
        if f.max_operand_stack>65535: errors.append(f"{f.name}: declared stack maximum exceeds format limit")
        if tuple(f.local_slot_types[:len(f.param_types)])!=f.param_types: errors.append(f"{f.name}: parameter/local type metadata mismatch")
        ins={}; boundaries=set(); pos=0
        while pos<len(f.code):
            start=pos; boundaries.add(start)
            try: op=Op(f.code[pos])
            except ValueError: errors.append(f"{f.name}@{pos}: invalid opcode"); break
            pos+=1; n=OPERANDS.get(op,0)
            if pos+n>len(f.code): errors.append(f"{f.name}@{start}: truncated operands"); break
            raw=f.code[pos:pos+n]; pos+=n
            vals=()
            if op in (Op.CONST,Op.JUMP,Op.JUMP_IF_FALSE): vals=(struct.unpack("<I",raw)[0],)
            elif op in (Op.LOAD_LOCAL,Op.STORE_LOCAL): vals=(struct.unpack("<H",raw)[0],)
            elif op is Op.CALL: vals=struct.unpack("<HB",raw)
            elif op is Op.RETURN: vals=(raw[0],)
            ins[start]=(op,vals,pos)
        boundaries.add(len(f.code))
        for off,(op,args,nxt) in ins.items():
            if op is Op.CONST and args[0]>=len(program.constants): errors.append(f"{f.name}@{off}: constant index out of range")
            if op in (Op.LOAD_LOCAL,Op.STORE_LOCAL) and args[0]>=len(f.local_slot_types): errors.append(f"{f.name}@{off}: local slot out of range")
            if op in (Op.JUMP,Op.JUMP_IF_FALSE) and (args[0] not in boundaries or args[0]>=len(f.code)): errors.append(f"{f.name}@{off}: branch target is not an instruction boundary")
            if op is Op.CALL and (args[0]>=len(program.functions) or (args[0]<len(program.functions) and args[1]!=len(program.functions[args[0]].param_types))): errors.append(f"{f.name}@{off}: invalid call target or arity")
            if op is Op.RETURN and args[0] not in (0,1): errors.append(f"{f.name}@{off}: invalid return operand")
            if op not in (Op.JUMP,Op.JUMP_IF_FALSE,Op.RETURN) and nxt==len(f.code):
                # Only reachable execution is required to avoid fallthrough; checked by the worklist below.
                pass
        decodings.append((ins,boundaries))
    if errors: return VerificationResult(False,tuple(errors),tuple(0 for _ in program.functions))
    for fi,f in enumerate(program.functions):
        ins,bounds=decodings[fi]
        if 0 not in ins: errors.append(f"{f.name}: empty function code"); observed.append(0); continue
        states={0:((),frozenset(range(len(f.param_types))))}; queue=deque([0]); maxstack=0
        while queue:
            off=queue.popleft(); stack,init=states[off]; op,args,nxt=ins[off]; stack=list(stack); init=set(init)
            def pop(expected=None):
                if not stack: raise ValueError("operand stack underflow")
                typ=stack.pop()
                if expected is not None and typ is not expected: raise ValueError(f"expected {expected.value}, got {typ.value}")
                return typ
            maxstack=max(maxstack,len(stack))
            try:
                succ=[]
                if op is Op.CONST: stack.append(program.constants[args[0]].type)
                elif op is Op.LOAD_LOCAL:
                    slot=args[0]
                    if slot not in init: raise ValueError(f"read of uninitialized local slot {slot}")
                    stack.append(f.local_slot_types[slot])
                elif op is Op.STORE_LOCAL:
                    slot=args[0]; typ=pop(f.local_slot_types[slot]); init.add(slot)
                elif op is Op.POP: pop()
                elif op is Op.DUP:
                    if not stack: raise ValueError("operand stack underflow")
                    stack.append(stack[-1])
                elif op is Op.NEG: pop(Type.INT); stack.append(Type.INT)
                elif op is Op.NOT: pop(Type.BOOL); stack.append(Type.BOOL)
                elif op in (Op.ADD,Op.SUB,Op.MUL,Op.DIV,Op.MOD): pop(Type.INT); pop(Type.INT); stack.append(Type.INT)
                elif op in (Op.LT,Op.LE,Op.GT,Op.GE): pop(Type.INT); pop(Type.INT); stack.append(Type.BOOL)
                elif op in (Op.EQ,Op.NE):
                    a=pop(); b=pop()
                    if a is not b or a is Type.VOID: raise ValueError("equality operands must have matching non-void types")
                    stack.append(Type.BOOL)
                elif op is Op.JUMP: succ=[args[0]]
                elif op is Op.JUMP_IF_FALSE: pop(Type.BOOL); succ=[args[0],nxt]
                elif op is Op.CALL:
                    callee=program.functions[args[0]]; argc=args[1]
                    actual=[pop() for _ in range(argc)][::-1]
                    if tuple(actual)!=callee.param_types: raise ValueError("call argument type mismatch")
                    if callee.return_type is not Type.VOID: stack.append(callee.return_type)
                elif op is Op.PRINT:
                    if pop() not in (Type.INT,Type.BOOL,Type.STRING): raise ValueError("PRINT requires int, bool, or string")
                elif op is Op.RETURN:
                    has=bool(args[0])
                    if has:
                        if f.return_type is Type.VOID: raise ValueError("void function returns a value")
                        pop(f.return_type)
                    elif f.return_type is not Type.VOID: raise ValueError("non-void function returns no value")
                    if stack: raise ValueError("stray values at return")
                maxstack=max(maxstack,len(stack))
                if op not in (Op.JUMP,Op.JUMP_IF_FALSE,Op.RETURN):
                    if nxt>=len(f.code): raise ValueError("fallthrough past function code")
                    succ.append(nxt)
                for target in succ:
                    if target not in ins:
                        errors.append(f"{f.name}@{off}: control flow falls through past code")
                        continue
                    state=(tuple(stack),frozenset(init))
                    if target not in states: states[target]=state; queue.append(target)
                    else:
                        oldstack,oldinit=states[target]
                        if oldstack!=state[0]: raise ValueError(f"incompatible stack at join {target}")
                        merged=oldinit & state[1]
                        if merged!=oldinit: states[target]=(oldstack,merged); queue.append(target)
            except (ValueError,IndexError) as e:
                errors.append(f"{f.name}@{off}: {e}")
        observed.append(maxstack)
        if f.max_operand_stack<maxstack: errors.append(f"{f.name}: declared stack maximum is too small")
    return VerificationResult(not errors,tuple(errors),tuple(observed))
