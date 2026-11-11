"""Canonical bytecode model, v1 binary codec, and TAC assembler."""
from dataclasses import dataclass, replace
from enum import IntEnum
from collections import deque
import struct
from .tac import ModuleIR
from .typesys import Type
from .sema import TypedProgram, TypedFunction
from . import ast_nodes as A


class Op(IntEnum):
    CONST=1; LOAD_LOCAL=2; STORE_LOCAL=3; POP=4; DUP=5; NEG=6; NOT=7
    ADD=8; SUB=9; MUL=10; DIV=11; MOD=12; EQ=13; NE=14; LT=15; LE=16; GT=17; GE=18
    JUMP=19; JUMP_IF_FALSE=20; CALL=21; PRINT=22; RETURN=23

TYPE_TO_TAG={Type.INT:1,Type.BOOL:2,Type.STRING:3,Type.VOID:4}
TAG_TO_TYPE={v:k for k,v in TYPE_TO_TAG.items()}


@dataclass(frozen=True, slots=True)
class Constant:
    type: Type
    value: int | bool | str


@dataclass(frozen=True, slots=True)
class BytecodeFunction:
    name: str
    return_type: Type
    param_types: tuple[Type,...]
    local_slot_types: tuple[Type,...]
    code: bytes
    max_operand_stack: int = 0


@dataclass(frozen=True, slots=True)
class BytecodeProgram:
    constants: tuple[Constant,...]
    functions: tuple[BytecodeFunction,...]
    version: int = 1


class BytecodeError(ValueError): pass
class BytecodeLimitError(BytecodeError): pass


def _put(fmt,*args): return struct.pack("<"+fmt,*args)
def _read(data,pos,fmt):
    size=struct.calcsize("<"+fmt)
    if pos+size>len(data): raise BytecodeError("truncated bytecode")
    return struct.unpack_from("<"+fmt,data,pos),pos+size


def _check_code_size(current,additional):
    if current+additional>0xffffffff:
        raise BytecodeLimitError("function code exceeds format limit")


def _check_stack_limit(function,peak):
    if peak>65535:
        raise BytecodeLimitError(f"{function}: operand stack exceeds bytecode format limit")


def _emit_instruction(code,op,*operands):
    size=1+sum(len(value) if isinstance(value,(bytes,bytearray)) else 1 for value in operands)
    _check_code_size(len(code),size)
    code.append(int(op))
    for value in operands:
        code.extend(value if isinstance(value,(bytes,bytearray)) else bytes([value]))


class _StackifyError(Exception): pass


def serialize(program:BytecodeProgram)->bytes:
    if not isinstance(program,BytecodeProgram): raise BytecodeError("invalid bytecode program model")
    if not isinstance(program.constants,tuple) or not isinstance(program.functions,tuple):
        raise BytecodeError("program constants and functions must be tuples")
    if type(program.version) is not int or program.version!=1: raise BytecodeError("unsupported bytecode version")
    if len(program.functions)>65535: raise BytecodeLimitError("too many functions")
    if len(program.constants)>0xffffffff: raise BytecodeLimitError("too many constants")
    for c in program.constants:
        if not isinstance(c,Constant): raise BytecodeError("invalid constant pool entry")
        if c.type is Type.INT:
            if type(c.value) is not int or not -(1<<63)<=c.value<(1<<63): raise BytecodeError("invalid signed i64 constant")
        elif c.type is Type.BOOL:
            if type(c.value) is not bool: raise BytecodeError("invalid bool constant")
        elif c.type is Type.STRING:
            if not isinstance(c.value,str): raise BytecodeError("invalid string constant")
            try: raw=c.value.encode("utf-8","strict")
            except UnicodeEncodeError as error: raise BytecodeError("invalid UTF-8 string constant") from error
            if len(raw)>0xffffffff: raise BytecodeLimitError("string constant exceeds format limit")
        else: raise BytecodeError("void or invalid constant type")
    out=bytearray(b"MLBC"+_put("HHII",program.version,0,len(program.functions),len(program.constants)))
    for c in program.constants:
        if c.type is Type.INT: out+=b"\x01"+_put("q",c.value)
        elif c.type is Type.BOOL: out+=b"\x02"+_put("B",int(c.value))
        else:
            raw=c.value.encode("utf-8","strict")
            out+=b"\x03"+_put("I",len(raw))+raw
    names={}
    for i,c in enumerate(program.constants):
        if c.type is Type.STRING: names.setdefault(c.value,i)
    for f in program.functions:
        if not isinstance(f,BytecodeFunction): raise BytecodeError("invalid function record")
        if not isinstance(f.name,str): raise BytecodeError("invalid function name")
        if f.name not in names: raise BytecodeError("function name missing from string constant pool")
        if not isinstance(f.return_type,Type): raise BytecodeError("invalid function return type")
        if not isinstance(f.param_types,tuple) or not isinstance(f.local_slot_types,tuple):
            raise BytecodeError("parameter and local types must be tuples")
        if len(f.param_types)>255 or len(f.local_slot_types)>65535: raise BytecodeLimitError("function metadata limit exceeded")
        if any(not isinstance(t,Type) or t is Type.VOID for t in f.param_types+f.local_slot_types):
            raise BytecodeError("void or invalid parameter/local type")
        if tuple(f.local_slot_types[:len(f.param_types)])!=f.param_types: raise BytecodeError("parameter/local type metadata mismatch")
        if type(f.max_operand_stack) is not int or not 0<=f.max_operand_stack<=65535:
            raise BytecodeLimitError("function stack maximum exceeds format limit")
        if not isinstance(f.code,bytes): raise BytecodeError("function code must be bytes")
        if len(f.code)>0xffffffff: raise BytecodeLimitError("function code exceeds format limit")
        out+=_put("IBB",names[f.name],TYPE_TO_TAG[f.return_type],len(f.param_types))
        out+=bytes(TYPE_TO_TAG[t] for t in f.param_types)
        out+=_put("H",len(f.local_slot_types))+bytes(TYPE_TO_TAG[t] for t in f.local_slot_types)
        out+=_put("HI",f.max_operand_stack,len(f.code))+f.code
    return bytes(out)


def deserialize(data:bytes)->BytecodeProgram:
    if not isinstance(data,bytes): raise BytecodeError("bytecode container must be bytes")
    if len(data)<16 or data[:4]!=b"MLBC": raise BytecodeError("invalid bytecode magic/header")
    (version,flags,nf,nc),pos=_read(data,4,"HHII")
    if version!=1 or flags!=0: raise BytecodeError("unsupported bytecode version or flags")
    if nf>65535: raise BytecodeError("function count exceeds bytecode format limit")
    if nc>len(data)-pos: raise BytecodeError("constant count exceeds remaining container length")
    constants=[]
    for _ in range(nc):
        if pos>=len(data): raise BytecodeError("truncated constant pool")
        tag=data[pos]; pos+=1
        if tag==1: (v,),pos=_read(data,pos,"q"); constants.append(Constant(Type.INT,v))
        elif tag==2:
            (v,),pos=_read(data,pos,"B")
            if v not in (0,1): raise BytecodeError("invalid bool constant")
            constants.append(Constant(Type.BOOL,bool(v)))
        elif tag==3:
            (n,),pos=_read(data,pos,"I")
            if pos+n>len(data): raise BytecodeError("truncated string constant")
            try: v=data[pos:pos+n].decode("utf-8","strict")
            except UnicodeDecodeError as e: raise BytecodeError("invalid UTF-8 constant") from e
            pos+=n; constants.append(Constant(Type.STRING,v))
        else: raise BytecodeError("invalid constant tag")
    funcs=[]
    def tagtype(tag):
        if tag not in TAG_TO_TYPE: raise BytecodeError("invalid type tag")
        return TAG_TO_TYPE[tag]
    for _ in range(nf):
        (name_idx,rt,pc),pos=_read(data,pos,"IBB")
        if name_idx>=len(constants) or constants[name_idx].type is not Type.STRING: raise BytecodeError("invalid function name index")
        if pos+pc>len(data): raise BytecodeError("truncated parameter types")
        pts=tuple(tagtype(t) for t in data[pos:pos+pc]); pos+=pc
        (slots,),pos=_read(data,pos,"H")
        if pos+slots>len(data): raise BytecodeError("truncated local types")
        sts=tuple(tagtype(t) for t in data[pos:pos+slots]); pos+=slots
        (maximum,length),pos=_read(data,pos,"HI")
        if pos+length>len(data): raise BytecodeError("truncated code")
        code=data[pos:pos+length]; pos+=length
        funcs.append(BytecodeFunction(constants[name_idx].value,tagtype(rt),pts,sts,code,maximum))
    if pos!=len(data): raise BytecodeError("trailing bytes")
    return BytecodeProgram(tuple(constants),tuple(funcs),version)


def assemble(module:ModuleIR)->BytecodeProgram:
    # ModuleIR is the authoritative input to assembly. In particular, the
    # compiler API may attach TypedProgram provenance for source maps and
    # diagnostics, but provenance must not bypass the optimized IR.
    if len(module.functions)>65535: raise BytecodeLimitError("function count exceeds bytecode format limit")
    pool=[]; indexes={}
    def const(value,typ):
        key=(typ,value)
        if key not in indexes:
            if len(pool)>=0xffffffff: raise BytecodeLimitError("constant pool exceeds format limit")
            indexes[key]=len(pool); pool.append(Constant(typ,value))
        return indexes[key]
    # Function names are string constants and share the canonical pool.
    for fn in module.functions: const(fn.name,Type.STRING)
    result=[]
    for fn in module.functions:
        try:
            code=_assemble_stack_function(fn,const)
            slot_types=fn.slot_types
        except _StackifyError:
            register_slots,spill_types=_allocate_register_slots(fn)
            slot_types=fn.slot_types+spill_types
            if len(slot_types)>65535: raise BytecodeLimitError(f"{fn.name}: locals and live TAC spill slots exceed bytecode slot limit")
            code=_assemble_spilled_function(fn,register_slots,const)
        if len(fn.param_types)>255: raise BytecodeLimitError(f"{fn.name}: parameter count exceeds bytecode format limit")
        if len(code)>0xffffffff: raise BytecodeLimitError(f"{fn.name}: code length exceeds bytecode format limit")
        result.append(BytecodeFunction(fn.name,fn.return_type,fn.param_types,slot_types,code,65535))
    if len(pool)>0xffffffff: raise BytecodeLimitError("constant pool exceeds format limit")
    program=BytecodeProgram(tuple(pool),tuple(result))
    from .verifier import verify
    verified=verify(program)
    for fn,peak in zip(program.functions,verified.max_stacks): _check_stack_limit(fn.name,peak)
    if not verified.valid: raise BytecodeError("assembled bytecode failed verification: "+"; ".join(verified.errors))
    funcs=tuple(replace(f,max_operand_stack=verified.max_stacks[i]) for i,f in enumerate(program.functions))
    return BytecodeProgram(program.constants,funcs)


def _register_uses(fn):
    uses=[0]*len(fn.register_types)
    for block in fn.blocks:
        for ins in block.instructions:
            if ins.op=="STORE_SLOT": regs=(ins.args[1],)
            elif ins.op=="CALL": regs=tuple(ins.args[1])
            elif ins.op in ("PRINT","MOVE","NEG","NOT","POS"): regs=(ins.args[0],)
            elif ins.op in ("ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","LE","GT","GE"):
                regs=tuple(ins.args)
            else: regs=()
            for reg in regs: uses[int(reg)]+=1
        term=block.terminator
        if term.op=="BRANCH": uses[int(term.args[0])]+=1
        elif term.op=="RETURN" and term.args[0] is not None: uses[int(term.args[0])]+=1
    return uses


def _tac_targets(block):
    term=block.terminator
    if term.op=="JUMP": return (int(term.args[0]),)
    if term.op=="BRANCH": return (int(term.args[1]),int(term.args[2]))
    if term.op=="FALLTHROUGH": return (block.id+1,)
    return ()


def _register_definitions(fn):
    definitions={}
    for block in fn.blocks:
        for index,ins in enumerate(block.instructions):
            if ins.dest is None: continue
            reg=int(ins.dest)
            definitions[reg]=None if reg in definitions else (block.id,index,ins)
    return definitions


def _can_recompute(reg,block_id,before_index,replay_index,definitions,blocks,visiting=()):
    """Allow replay only for pure same-block values whose local reads stayed unchanged."""
    if reg in visiting: return False
    location=definitions.get(reg)
    if location is None or location[0]!=block_id or location[1]>=before_index: return False
    _,index,ins=location; op=ins.op; nested=visiting+(reg,)
    if op=="CONST": return True
    if op=="LOAD_SLOT":
        slot=int(ins.args[0]); block=blocks[block_id]
        return not any(x.op=="STORE_SLOT" and int(x.args[0])==slot
                       for x in block.instructions[index+1:replay_index])
    if op=="MOVE": return _can_recompute(int(ins.args[0]),block_id,index,replay_index,definitions,blocks,nested)
    if op in ("NEG","NOT","POS"):
        return _can_recompute(int(ins.args[0]),block_id,index,replay_index,definitions,blocks,nested)
    if op in ("ADD","SUB","MUL","EQ","NE","LT","LE","GT","GE"):
        return all(_can_recompute(int(src),block_id,index,replay_index,definitions,blocks,nested) for src in ins.args)
    return False


def _stackify_states(fn,uses):
    blocks={b.id:b for b in fn.blocks}
    if fn.entry not in blocks: raise _StackifyError("missing entry block")
    definitions=_register_definitions(fn); recompute_moves=set(); duplicated_operands={}
    incoming={fn.entry:()}; pending=deque([fn.entry])
    while pending:
        block_id=pending.popleft(); block=blocks[block_id]
        stack=list(incoming[block_id])
        def require(regs,op,site=None):
            regs=tuple(int(r) for r in regs)
            if len(stack)<len(regs) or tuple(stack[-len(regs):])!=regs:
                if (len(regs)>1 and all(reg==regs[0] for reg in regs)
                    and uses[regs[0]]==len(regs) and stack and stack[-1]==regs[0]):
                    duplicated_operands[site]=len(regs)-1
                    stack.extend((regs[0],)*(len(regs)-1))
                else: raise _StackifyError(f"{block_id}: {op} operands are not on top of the stack")
            if regs: del stack[-len(regs):]
        for index,ins in enumerate(block.instructions):
            op=ins.op; dest=None if ins.dest is None else int(ins.dest)
            if op in ("CONST","LOAD_SLOT"):
                stack.append(dest)
            elif op=="STORE_SLOT": require((ins.args[1],),op)
            elif op=="MOVE":
                src=int(ins.args[0])
                if stack and stack[-1]==src:
                    if uses[src]==1: stack.pop()
                elif _can_recompute(src,block_id,index,index,definitions,blocks):
                    recompute_moves.add((block_id,index))
                else: raise _StackifyError("MOVE source is unavailable for stack copying")
                stack.append(dest)
            elif op in ("NEG","NOT","POS"):
                require((ins.args[0],),op); stack.append(dest)
            elif op in ("ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","LE","GT","GE"):
                require(ins.args,op,(block_id,index)); stack.append(dest)
            elif op=="CALL":
                _target,args=ins.args; require(args,op,(block_id,index))
                if dest is not None: stack.append(dest)
            elif op=="PRINT": require((ins.args[0],),op)
            else: raise _StackifyError(f"unsupported TAC instruction {op}")
            if dest is not None and uses[dest]==0:
                if not stack or stack[-1]!=dest: raise _StackifyError("unused result is not at stack top")
                stack.pop()
        term=block.terminator
        if term.op=="BRANCH": require((term.args[0],),"BRANCH")
        elif term.op=="RETURN":
            if term.args[0] is not None: require((term.args[0],),"RETURN")
            if stack: raise _StackifyError("stray values at RETURN")
        elif term.op not in ("JUMP","FALLTHROUGH","UNREACHABLE","TRAP"):
            raise _StackifyError(f"unsupported TAC terminator {term.op}")
        if term.op=="TRAP": raise BytecodeError("TAC TRAP terminators have no v1 bytecode encoding")
        outgoing=tuple(stack)
        for target in _tac_targets(block):
            if target not in blocks: raise _StackifyError(f"branch to missing block {target}")
            old=incoming.get(target)
            if old is None:
                incoming[target]=outgoing; pending.append(target)
            elif old!=outgoing:
                raise _StackifyError(f"incompatible operand stack at block {target}")
    return incoming,recompute_moves,definitions,duplicated_operands


def _assemble_stack_function(fn,const):
    uses=_register_uses(fn); incoming,recompute_moves,definitions,duplicated_operands=_stackify_states(fn,uses)
    code=bytearray(); offsets={}; patches=[]
    emit=lambda op,*operands:_emit_instruction(code,op,*operands)
    for block in fn.blocks:
        offsets[block.id]=len(code)
        if block.id not in incoming:
            emit(Op.RETURN,0)
            continue
        for index,ins in enumerate(block.instructions):
            for _ in range(duplicated_operands.get((block.id,index),0)): emit(Op.DUP)
            op=ins.op; dest=None if ins.dest is None else int(ins.dest)
            if op=="CONST": emit(Op.CONST,struct.pack("<I",const(ins.args[0],ins.type)))
            elif op=="LOAD_SLOT": emit(Op.LOAD_LOCAL,struct.pack("<H",int(ins.args[0])))
            elif op=="STORE_SLOT": emit(Op.STORE_LOCAL,struct.pack("<H",int(ins.args[0])))
            elif op=="MOVE":
                src=int(ins.args[0])
                if (block.id,index) in recompute_moves:
                    _emit_recomputed_value(src,definitions,emit,const)
                elif uses[src]>1: emit(Op.DUP)
            elif op=="NEG": emit(Op.NEG)
            elif op=="NOT": emit(Op.NOT)
            elif op=="POS": pass
            elif op in ("ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","LE","GT","GE"): emit(Op[op])
            elif op=="CALL":
                target,args=ins.args
                emit(Op.CALL,struct.pack("<H",int(target)),bytes([len(args)]))
            elif op=="PRINT": emit(Op.PRINT)
            else: raise _StackifyError(f"unsupported TAC instruction {op}")
            if dest is not None and uses[dest]==0: emit(Op.POP)
        term=block.terminator
        if term.op=="JUMP":
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[0])))
        elif term.op=="BRANCH":
            emit(Op.JUMP_IF_FALSE,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[2])))
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[1])))
        elif term.op=="RETURN": emit(Op.RETURN,int(term.args[0] is not None))
        elif term.op=="UNREACHABLE":
            # Preserve non-fallthrough behavior if malformed control flow reaches this block.
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,block.id))
        elif term.op=="FALLTHROUGH":
            if block.id+1>=len(fn.blocks): raise BytecodeError("fallthrough block is not followed by its target")
        elif term.op=="TRAP": raise BytecodeError("TAC TRAP terminators have no v1 bytecode encoding")
        else: raise _StackifyError(f"unsupported TAC terminator {term.op}")
    for at,target in patches:
        if target not in offsets: raise BytecodeError(f"branch to missing block {target}")
        code[at:at+4]=struct.pack("<I",offsets[target])
    return bytes(code)


def _emit_recomputed_value(reg,definitions,emit,const):
    location=definitions.get(reg)
    if location is None: raise _StackifyError(f"v{reg} has no unique definition")
    ins=location[2]; op=ins.op
    if op=="CONST": emit(Op.CONST,struct.pack("<I",const(ins.args[0],ins.type)))
    elif op=="LOAD_SLOT": emit(Op.LOAD_LOCAL,struct.pack("<H",int(ins.args[0])))
    elif op=="MOVE": _emit_recomputed_value(int(ins.args[0]),definitions,emit,const)
    elif op in ("NEG","NOT","POS"):
        _emit_recomputed_value(int(ins.args[0]),definitions,emit,const)
        if op=="NEG": emit(Op.NEG)
        elif op=="NOT": emit(Op.NOT)
    elif op in ("ADD","SUB","MUL","EQ","NE","LT","LE","GT","GE"):
        _emit_recomputed_value(int(ins.args[0]),definitions,emit,const)
        _emit_recomputed_value(int(ins.args[1]),definitions,emit,const)
        emit(Op[op])
    else: raise _StackifyError(f"v{reg} cannot be recomputed from {op}")


def _assemble_spilled_function(fn,register_slots,const):
    code=bytearray(); offsets={}; patches=[]
    blocks={b.id:b for b in fn.blocks}; reachable=set(); pending=[fn.entry]
    while pending:
        block_id=pending.pop()
        if block_id in reachable or block_id not in blocks: continue
        reachable.add(block_id); pending.extend(_tac_targets(blocks[block_id]))
    emit=lambda op,*operands:_emit_instruction(code,op,*operands)
    def load(reg): emit(Op.LOAD_LOCAL,struct.pack("<H",register_slots[int(reg)]))
    def store(reg): emit(Op.STORE_LOCAL,struct.pack("<H",register_slots[int(reg)]))
    for block in fn.blocks:
        offsets[block.id]=len(code)
        for ins in block.instructions:
            op=ins.op
            if op=="CONST": emit(Op.CONST,struct.pack("<I",const(ins.args[0],ins.type))); store(ins.dest)
            elif op=="LOAD_SLOT": emit(Op.LOAD_LOCAL,struct.pack("<H",int(ins.args[0]))); store(ins.dest)
            elif op=="STORE_SLOT": load(ins.args[1]); emit(Op.STORE_LOCAL,struct.pack("<H",int(ins.args[0])))
            elif op=="MOVE": load(ins.args[0]); store(ins.dest)
            elif op in ("NEG","NOT"):
                load(ins.args[0]); emit(Op.NEG if op=="NEG" else Op.NOT); store(ins.dest)
            elif op=="POS": load(ins.args[0]); store(ins.dest)
            elif op in ("ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","LE","GT","GE"):
                load(ins.args[0]); load(ins.args[1]); emit(Op[op]); store(ins.dest)
            elif op=="CALL":
                target,args=ins.args
                for reg in args: load(reg)
                emit(Op.CALL,struct.pack("<H",int(target)),bytes([len(args)]))
                if ins.dest is not None: store(ins.dest)
            elif op=="PRINT": load(ins.args[0]); emit(Op.PRINT)
            else: raise BytecodeError(f"unsupported TAC instruction {op}")
        term=block.terminator
        if term.op=="JUMP":
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[0])))
        elif term.op=="BRANCH":
            load(term.args[0]); emit(Op.JUMP_IF_FALSE,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[2])))
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,int(term.args[1])))
        elif term.op=="RETURN":
            val=term.args[0]
            if val is not None: load(val)
            emit(Op.RETURN,int(val is not None))
        elif term.op=="UNREACHABLE":
            emit(Op.JUMP,b"\0\0\0\0"); patches.append((len(code)-4,block.id))
        elif term.op=="TRAP":
            if block.id in reachable: raise BytecodeError("TAC TRAP terminators have no v1 bytecode encoding")
            emit(Op.RETURN,0)
        elif term.op=="FALLTHROUGH":
            if block.id+1>=len(fn.blocks): raise BytecodeError("fallthrough block is not followed by its target")
        else: raise BytecodeError(f"unsupported TAC terminator {term.op}")
    for at,target in patches:
        if target not in offsets: raise BytecodeError(f"branch to missing block {target}")
        code[at:at+4]=struct.pack("<I",offsets[target])
    return bytes(code)


def _allocate_register_slots(fn):
    """Reuse typed bytecode slots for TAC registers with disjoint live ranges."""
    from .dataflow import analyze_liveness, instruction_uses

    interference={reg:set() for reg in range(len(fn.register_types))}
    live=analyze_liveness(fn)
    for block in fn.blocks:
        current=set(live.live_out[block.id])
        term=block.terminator
        if term.op=="BRANCH": current.add(int(term.args[0]))
        elif term.op=="RETURN" and term.args[0] is not None: current.add(int(term.args[0]))
        for ins in reversed(block.instructions):
            if ins.dest is not None:
                dest=int(ins.dest)
                for other in current:
                    if other!=dest:
                        interference[dest].add(other)
                        interference[other].add(dest)
                current.discard(dest)
            current.update(instruction_uses(ins))

    order=sorted(interference,key=lambda reg:(-len(interference[reg]),reg))
    spill_types=[]; members=[]; register_slots=[]
    for reg in order:
        chosen=None
        for color,used in enumerate(members):
            if spill_types[color] is fn.register_types[reg] and not (interference[reg]&used):
                chosen=color; break
        if chosen is None:
            chosen=len(spill_types); spill_types.append(fn.register_types[reg]); members.append(set())
        members[chosen].add(reg)
        register_slots.append((reg,len(fn.slot_types)+chosen))
    mapping=[0]*len(fn.register_types)
    for reg,slot in register_slots: mapping[reg]=slot
    return tuple(mapping),tuple(spill_types)


class _StackEmitter:
    """Direct stack lowering from typed syntax; source locals remain the only slots."""
    def __init__(self,typed:TypedProgram,fn:TypedFunction,pool,indexes,optimize=True):
        self.typed=typed; self.fn=fn; self.pool=pool; self.indexes=indexes
        self.optimize=optimize
        self.code=bytearray(); self.labels={}; self.patches=[]; self.label_no=0
    def label(self):
        value=self.label_no; self.label_no+=1; return value
    def mark(self,label): self.labels[label]=len(self.code)
    def emit(self,op,*operands):
        _emit_instruction(self.code,op,*operands)
    def const(self,value,typ):
        key=(typ,value)
        if key not in self.indexes:
            if len(self.pool)>=0xffffffff: raise BytecodeError("constant pool exceeds format limit")
            self.indexes[key]=len(self.pool); self.pool.append(Constant(typ,value))
        self.emit(Op.CONST,struct.pack("<I",self.indexes[key]))
    def jump(self,op,target):
        start=len(self.code); _emit_instruction(self.code,op,b"\0\0\0\0"); self.patches.append((start+1,target))
    def constant_bool(self,e):
        folded=_eval_constant(e)
        if folded is not None and folded[0] is Type.BOOL: return folded[1]
        if isinstance(e,A.BoolLiteral): return e.value
        if isinstance(e,A.UnaryExpr) and e.op=="!":
            value=self.constant_bool(e.operand)
            return None if value is None else not value
        if isinstance(e,A.BinaryExpr) and e.op=="&&":
            a=self.constant_bool(e.left); b=self.constant_bool(e.right)
            if a is False or b is False: return False
            return True if a is True and b is True else None
        if isinstance(e,A.BinaryExpr) and e.op=="||":
            a=self.constant_bool(e.left); b=self.constant_bool(e.right)
            if a is True or b is True: return True
            return False if a is False and b is False else None
        return None
    def expression(self,e):
        if self.optimize:
            folded=_eval_constant(e)
            if folded is not None:
                self.const(folded[1],folded[0]); return
        if isinstance(e,A.IntLiteral): self.const(e.value,Type.INT)
        elif isinstance(e,A.BoolLiteral): self.const(e.value,Type.BOOL)
        elif isinstance(e,A.StringLiteral): self.const(e.value,Type.STRING)
        elif isinstance(e,A.NameExpr):
            sym=self.typed.resolved_symbols[id(e)]; self.emit(Op.LOAD_LOCAL,struct.pack("<H",sym.slot))
        elif isinstance(e,A.AssignExpr):
            self.expression(e.value); self.emit(Op.DUP)
            sym=self.typed.resolved_symbols[id(e)]; self.emit(Op.STORE_LOCAL,struct.pack("<H",sym.slot))
        elif isinstance(e,A.UnaryExpr):
            if e.op=="-" and isinstance(e.operand,A.IntLiteral) and not e.operand.parenthesized and e.operand.value==1<<63:
                self.const(-(1<<63),Type.INT)
            else:
                self.expression(e.operand)
                if e.op=="-": self.emit(Op.NEG)
                elif e.op=="!": self.emit(Op.NOT)
        elif isinstance(e,A.BinaryExpr) and e.op in ("&&","||"):
            done=self.label(); alternative=self.label()
            self.expression(e.left)
            if e.op=="&&":
                self.jump(Op.JUMP_IF_FALSE,alternative); self.expression(e.right); self.jump(Op.JUMP,done)
                self.mark(alternative); self.const(False,Type.BOOL); self.mark(done)
            else:
                self.jump(Op.JUMP_IF_FALSE,alternative); self.const(True,Type.BOOL); self.jump(Op.JUMP,done)
                self.mark(alternative); self.expression(e.right); self.mark(done)
        elif isinstance(e,A.BinaryExpr):
            self.expression(e.left); self.expression(e.right)
            ops={"+":Op.ADD,"-":Op.SUB,"*":Op.MUL,"/":Op.DIV,"%":Op.MOD,"==":Op.EQ,"!=":Op.NE,
                 "<":Op.LT,"<=":Op.LE,">":Op.GT,">=":Op.GE}
            self.emit(ops[e.op])
        elif isinstance(e,A.CallExpr):
            for arg in e.args: self.expression(arg)
            if e.callee_name=="print": self.emit(Op.PRINT)
            else:
                fs=self.typed.resolved_symbols[id(e)]
                self.emit(Op.CALL,struct.pack("<H",fs.function_index),bytes([len(e.args)]))
        else: raise BytecodeError(f"unsupported typed expression {type(e).__name__}")
    def statement(self,s):
        if isinstance(s,A.Block):
            for item in s.statements: self.statement(item)
        elif isinstance(s,A.VarDecl):
            if s.initializer is not None:
                self.expression(s.initializer); sym=self.typed.resolved_symbols[id(s)]
                self.emit(Op.STORE_LOCAL,struct.pack("<H",sym.slot))
        elif isinstance(s,A.ExprStmt):
            self.expression(s.expr)
            if self.typed.expression_types[id(s.expr)] is not Type.VOID: self.emit(Op.POP)
        elif isinstance(s,A.ReturnStmt):
            has=s.value is not None
            if has: self.expression(s.value)
            self.emit(Op.RETURN,int(has))
        elif isinstance(s,A.IfStmt):
            otherwise=self.label(); done=self.label()
            constant=self.constant_bool(s.condition)
            self.expression(s.condition)
            if constant is None: self.jump(Op.JUMP_IF_FALSE,otherwise)
            else:
                self.emit(Op.POP)
                if not constant: self.jump(Op.JUMP,otherwise)
            self.statement(s.then_branch); self.jump(Op.JUMP,done)
            self.mark(otherwise)
            if s.else_branch is not None: self.statement(s.else_branch)
            self.mark(done)
        elif isinstance(s,A.WhileStmt):
            test=self.label(); done=self.label(); self.mark(test)
            constant=self.constant_bool(s.condition)
            self.expression(s.condition)
            if constant is None: self.jump(Op.JUMP_IF_FALSE,done)
            else:
                self.emit(Op.POP)
                if not constant: self.jump(Op.JUMP,done)
            if constant is False:
                self.mark(done); return
            self.statement(s.body); self.jump(Op.JUMP,test); self.mark(done)
        elif isinstance(s,(A.EmptyStmt,)): pass
        else: raise BytecodeError(f"unsupported typed statement {type(s).__name__}")
    def finish(self):
        self.statement(self.fn.declaration.body)
        # Keep every synthetic join label on an instruction boundary. For a
        # non-void function this sentinel is unreachable on semantically valid code.
        self.emit(Op.RETURN,0)
        for at,label in self.patches:
            if label not in self.labels: raise BytecodeError("unbound bytecode label")
            self.code[at:at+4]=struct.pack("<I",self.labels[label])
        return bytes(self.code)


def _wrap_i64(value):
    value &= (1<<64)-1
    return value-(1<<64) if value>>63 else value


def _trunc_div(a,b):
    if b==0 or (a==-(1<<63) and b==-1): raise ArithmeticError
    q=abs(a)//abs(b); return -q if (a<0)!=(b<0) else q


def _trunc_rem(a,b):
    if b==0: raise ArithmeticError
    if a==-(1<<63) and b==-1: return 0
    return a-_trunc_div(a,b)*b


def _eval_constant(e):
    if isinstance(e,A.IntLiteral) and e.value < (1<<63): return Type.INT,e.value
    if isinstance(e,A.BoolLiteral): return Type.BOOL,e.value
    if isinstance(e,A.StringLiteral): return Type.STRING,e.value
    if isinstance(e,A.UnaryExpr):
        if e.op=="-" and isinstance(e.operand,A.IntLiteral) and not e.operand.parenthesized and e.operand.value==1<<63: return Type.INT,-(1<<63)
        a=_eval_constant(e.operand)
        if a is None: return None
        if e.op=="!" and a[0] is Type.BOOL: return Type.BOOL,not a[1]
        if e.op=="-" and a[0] is Type.INT: return Type.INT,_wrap_i64(-a[1])
        if e.op=="+" and a[0] is Type.INT: return a
        return None
    if isinstance(e,A.BinaryExpr):
        left=_eval_constant(e.left)
        if e.op=="&&" and left==(Type.BOOL,False): return Type.BOOL,False
        if e.op=="||" and left==(Type.BOOL,True): return Type.BOOL,True
        right=_eval_constant(e.right)
        if left is None or right is None: return None
        a,b=left[1],right[1]; op=e.op
        if op=="&&": return Type.BOOL,bool(a and b)
        if op=="||": return Type.BOOL,bool(a or b)
        if op=="==": return Type.BOOL,a==b
        if op=="!=": return Type.BOOL,a!=b
        if op in ("<","<=",">",">="):
            return Type.BOOL,{"<":a<b,"<=":a<=b,">":a>b,">=":a>=b}[op]
        if op=="+": return Type.INT,_wrap_i64(a+b)
        if op=="-": return Type.INT,_wrap_i64(a-b)
        if op=="*": return Type.INT,_wrap_i64(a*b)
        if op in ("/","%"):
            try:
                return Type.INT,_trunc_div(a,b) if op=="/" else _trunc_rem(a,b)
            except ArithmeticError: return None
    return None


def assemble_typed(typed:TypedProgram,*,optimize=True)->BytecodeProgram:
    pool=[]; indexes={}
    def add(value,typ):
        key=(typ,value)
        if key not in indexes: indexes[key]=len(pool); pool.append(Constant(typ,value))
    for f in typed.functions: add(f.symbol.name,Type.STRING)
    result=[]
    for f in typed.functions:
        code=_StackEmitter(typed,f,pool,indexes,optimize).finish()
        if len(code)>0xffffffff: raise BytecodeError(f"{f.symbol.name}: bytecode function too large")
        result.append(BytecodeFunction(f.symbol.name,f.symbol.return_type,f.symbol.param_types,f.slot_types,code,65535))
    program=BytecodeProgram(tuple(pool),tuple(result))
    from .verifier import verify
    checked=verify(program)
    for fn,peak in zip(program.functions,checked.max_stacks): _check_stack_limit(fn.name,peak)
    if not checked.valid: raise BytecodeError("stack bytecode failed verification: "+"; ".join(checked.errors))
    funcs=tuple(replace(f,max_operand_stack=checked.max_stacks[i]) for i,f in enumerate(program.functions))
    return BytecodeProgram(program.constants,funcs)
