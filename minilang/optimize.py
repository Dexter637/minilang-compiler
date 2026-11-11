"""Conservative deterministic TAC optimizer."""
from dataclasses import replace
from .cfg import validate
from .dataflow import analyze_liveness, instruction_uses
from .tac import BasicBlock, FunctionIR, Instruction, ModuleIR, Terminator
from .typesys import Type


PURE={"CONST","LOAD_SLOT","MOVE","NEG","NOT","POS","ADD","SUB","MUL","EQ","NE","LT","LE","GT","GE"}
CSE_OPS={"ADD","SUB","MUL","EQ","NE","LT","LE","GT","GE","NEG","NOT","POS"}
MASK=(1<<64)-1
def wrap(v):
    v &= MASK
    return v-(1<<64) if v>>63 else v
def trunc_div(a,b):
    if b==0 or (a==-(1<<63) and b==-1): raise ArithmeticError
    q=abs(a)//abs(b); return -q if (a<0)!=(b<0) else q


def _fold_instruction(ins,constants,slots):
    op=ins.op; args=ins.args
    if op=="CONST": return ins,args[0]
    if op=="LOAD_SLOT" and args[0] in slots:
        return Instruction("CONST",ins.dest,(slots[args[0]],),ins.type,ins.span),slots[args[0]]
    values=[constants.get(x) for x in args if isinstance(x,int)]
    if op=="MOVE" and args[0] in constants:
        v=constants[args[0]]; return Instruction("CONST",ins.dest,(v,),ins.type,ins.span),v
    if op in ("NEG","NOT","POS") and args[0] in constants:
        a=constants[args[0]]
        v=wrap(-a) if op=="NEG" else not a if op=="NOT" else a
        return Instruction("CONST",ins.dest,(v,),ins.type,ins.span),v
    if op in ("ADD","SUB","MUL","EQ","NE","LT","LE","GT","GE") and all(x in constants for x in args):
        a,b=(constants[x] for x in args)
        v={"ADD":lambda:wrap(a+b),"SUB":lambda:wrap(a-b),"MUL":lambda:wrap(a*b),"EQ":lambda:a==b,"NE":lambda:a!=b,
           "LT":lambda:a<b,"LE":lambda:a<=b,"GT":lambda:a>b,"GE":lambda:a>=b}[op]()
        return Instruction("CONST",ins.dest,(v,),ins.type,ins.span),v
    if op in ("DIV","MOD") and all(x in constants for x in args):
        a,b=(constants[x] for x in args)
        try:
            if op=="DIV": v=trunc_div(a,b)
            elif b==0: raise ArithmeticError
            elif a==-(1<<63) and b==-1: v=0
            else: v=a-trunc_div(a,b)*b
            return Instruction("CONST",ins.dest,(v,),ins.type,ins.span),v
        except ArithmeticError: pass
    return ins,None


def _function(fn:FunctionIR)->FunctionIR:
    blocks_by_id={b.id:b for b in fn.blocks}
    reachable=set(); pending=[fn.entry]
    while pending:
        i=pending.pop()
        if i in reachable: continue
        reachable.add(i); pending.extend(blocks_by_id[i].successors)
    in_state={i:{} for i in reachable}; out_state={i:{} for i in reachable}
    def transfer(block,state):
        state=dict(state)
        for ins in block.instructions:
            dest=ins.dest
            if ins.op=="STORE_SLOT":
                reg=ins.args[1]; key=("r",reg); slot=("s",ins.args[0])
                if key in state: state[slot]=state[key]
                else: state.pop(slot,None)
                continue
            if ins.op=="CALL":
                if dest is not None: state.pop(("r",dest),None)
                continue
            regs={k[1]:v for k,v in state.items() if k[0]=="r"}
            slots={k[1]:v for k,v in state.items() if k[0]=="s"}
            _,value=_fold_instruction(ins,regs,slots)
            if dest is not None:
                state.pop(("r",dest),None)
                if value is not None: state[("r",dest)]=value
        return state
    converged=False
    for _ in range(max(4,len(reachable)*4)):
        changed=False
        for b in fn.blocks:
            if b.id not in reachable: continue
            if b.id==fn.entry: incoming={}
            else:
                preds=[out_state[p] for p in b.predecessors if p in reachable]
                incoming={}
                if preds:
                    for key,value in preds[0].items():
                        if all(key in p and p[key]==value for p in preds[1:]): incoming[key]=value
            outgoing=transfer(b,incoming)
            if incoming!=in_state[b.id] or outgoing!=out_state[b.id]:
                in_state[b.id]=incoming; out_state[b.id]=outgoing; changed=True
        if not changed:
            converged=True
            break
    if not converged: raise RuntimeError(f"constant propagation did not converge in {fn.name}")
    blocks=[]
    for b in fn.blocks:
        entry=in_state.get(b.id,{})
        constants={k[1]:v for k,v in entry.items() if k[0]=="r"}
        slots={k[1]:v for k,v in entry.items() if k[0]=="s"}
        rewritten=[]; cse={}
        for ins in b.instructions:
            cur,value=_fold_instruction(ins,constants,slots)
            if cur.dest is not None:
                constants.pop(cur.dest,None)
                if value is not None: constants[cur.dest]=value
            if cur.op=="STORE_SLOT":
                slot,reg=cur.args
                if reg in constants: slots[slot]=constants[reg]
                else: slots.pop(slot,None)
                cse.clear()
            elif cur.op=="CALL": slots.clear(); cse.clear()
            if cur.op in CSE_OPS:
                key=(cur.op,cur.args,cur.type)
                if key in cse:
                    cur=Instruction("MOVE",cur.dest,(cse[key],),cur.type,cur.span)
                    if cse[key] in constants: constants[cur.dest]=constants[cse[key]]
                elif cur.dest is not None: cse[key]=cur.dest
            # Register redefinition invalidates expressions that depend on that register.
            if cur.dest is not None:
                cse={k:v for k,v in cse.items() if cur.dest not in k[1]}
                if cur.op in CSE_OPS: cse[(cur.op,cur.args,cur.type)]=cur.dest
            rewritten.append(cur)
        term=b.terminator
        if term.op=="BRANCH" and term.args[0] in constants:
            target=term.args[1] if constants[term.args[0]] else term.args[2]
            term=Terminator("JUMP",(target,),term.span)
        blocks.append(replace(b,instructions=tuple(rewritten),terminator=term))
    fn=replace(fn,blocks=tuple(blocks))
    live=analyze_liveness(fn)
    blocks=[]
    for b in fn.blocks:
        needed=set(live.live_out[b.id])
        if b.terminator.op=="BRANCH": needed.add(b.terminator.args[0])
        if b.terminator.op=="RETURN" and b.terminator.args[0] is not None: needed.add(b.terminator.args[0])
        kept=[]
        for ins in reversed(b.instructions):
            side_effect=ins.op not in PURE or ins.op in ("DIV","MOD")
            if ins.dest is None or ins.dest in needed or side_effect:
                kept.append(ins)
                if ins.dest is not None: needed.discard(ins.dest)
                needed |= instruction_uses(ins)
        blocks.append(replace(b,instructions=tuple(reversed(kept))))
    fn=replace(fn,blocks=tuple(blocks))
    return _cleanup(fn)


def _cleanup(fn):
    byid={b.id:b for b in fn.blocks}; reachable=set(); todo=[fn.entry]
    def targets(block):
        t=block.terminator
        if t.op=="JUMP": return (t.args[0],)
        if t.op=="BRANCH": return (t.args[1],t.args[2])
        if t.op=="RETURN" and len(t.args)>1: return (t.args[1],)
        if t.op=="FALLTHROUGH": return (block.id+1,)
        return ()
    while todo:
        i=todo.pop()
        if i in reachable or i not in byid: continue
        reachable.add(i); todo.extend(targets(byid[i]))
    reachable.add(fn.exit)
    selected=[b for b in fn.blocks if b.id in reachable]
    selected=[replace(b,terminator=Terminator("FALLTHROUGH",(),b.terminator.span))
              if b.terminator.op=="JUMP" and b.terminator.args[0]==b.id+1 else b for b in selected]
    mapping={b.id:i for i,b in enumerate(selected)}
    remapped=[]
    for b in selected:
        t=b.terminator
        if t.op=="JUMP": t=replace(t,args=(mapping[t.args[0]],))
        elif t.op=="BRANCH": t=replace(t,args=(t.args[0],mapping[t.args[1]],mapping[t.args[2]]))
        elif t.op=="RETURN" and len(t.args)>1: t=replace(t,args=(t.args[0],mapping[t.args[1]]))
        remapped.append(replace(b,id=mapping[b.id],terminator=t,predecessors=(),successors=()))
    pred={b.id:set() for b in remapped}; succ={b.id:set() for b in remapped}
    for b in remapped:
        targets=(b.terminator.args[0],) if b.terminator.op=="JUMP" else (b.terminator.args[1],b.terminator.args[2]) if b.terminator.op=="BRANCH" else (b.terminator.args[1],) if b.terminator.op=="RETURN" and len(b.terminator.args)>1 else (b.id+1,) if b.terminator.op=="FALLTHROUGH" else ()
        for target in targets: succ[b.id].add(target); pred[target].add(b.id)
    remapped=[replace(b,predecessors=tuple(sorted(pred[b.id])),successors=tuple(sorted(succ[b.id]))) for b in remapped]
    return replace(fn,blocks=tuple(remapped),entry=mapping[fn.entry],exit=mapping[fn.exit])


def run(module_ir:ModuleIR,options=None)->ModuleIR:
    current=module_ir
    seen=set()
    for _ in range(8):
        nxt=ModuleIR(tuple(_function(fn) for fn in current.functions),current.typed_program)
        validate(nxt)
        key=repr(nxt)
        if key==repr(current): return nxt
        if key in seen: raise RuntimeError("optimizer convergence cycle")
        seen.add(key); current=nxt
    raise RuntimeError("optimizer failed to converge within 8 passes")
