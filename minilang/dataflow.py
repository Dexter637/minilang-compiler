"""Deterministic CFG dataflow helpers (initially register liveness)."""
from dataclasses import dataclass
from .tac import FunctionIR, Instruction


@dataclass(frozen=True, slots=True)
class Liveness:
    live_in: dict[int,frozenset[int]]
    live_out: dict[int,frozenset[int]]


@dataclass(frozen=True, slots=True)
class InOutMap:
    in_values: dict[int,object]
    out_values: dict[int,object]


def solve(fn:FunctionIR,*,direction:str,boundary,initial,meet,transfer,equal=lambda a,b:a==b)->InOutMap:
    """Solve a finite monotone dataflow problem in stable block order.

    `meet` receives predecessor OUT values (forward) or successor IN values
    (backward). `transfer(block, value)` computes the opposite boundary.
    """
    if direction not in ("forward","backward"): raise ValueError("direction must be forward or backward")
    blocks={b.id:b for b in fn.blocks}; reachable=set(); todo=[fn.entry]
    while todo:
        i=todo.pop()
        if i in reachable: continue
        reachable.add(i); todo.extend(blocks[i].successors)
    ins={i:initial for i in reachable}; outs={i:initial for i in reachable}
    order=[b.id for b in fn.blocks if b.id in reachable]
    changed=True; iterations=0; bound=max(1,len(order)*len(order)*4)
    while changed:
        changed=False; iterations+=1
        if iterations>bound: raise RuntimeError("dataflow did not converge")
        for i in order if direction=="forward" else reversed(order):
            b=blocks[i]
            if direction=="forward":
                pred=[outs[p] for p in b.predecessors if p in reachable]
                incoming=boundary if i==fn.entry else meet(pred) if pred else initial
                outgoing=transfer(b,incoming)
            else:
                succ=[ins[s] for s in b.successors if s in reachable]
                outgoing=boundary if not succ else meet(succ)
                incoming=transfer(b,outgoing)
            if not equal(ins[i],incoming) or not equal(outs[i],outgoing):
                ins[i]=incoming; outs[i]=outgoing; changed=True
    return InOutMap(dict(ins),dict(outs))


def instruction_uses(ins:Instruction)->set[int]:
    if ins.op in ("LOAD_SLOT","CONST"): return set()
    if ins.op=="STORE_SLOT": return {int(ins.args[1])}
    if ins.op=="CALL": return set(ins.args[1])
    if ins.op=="PRINT": return {int(ins.args[0])}
    if ins.op=="MOVE": return {int(ins.args[0])}
    if ins.op in ("NEG","NOT","POS"): return {int(ins.args[0])}
    if ins.op in ("ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","LE","GT","GE"):
        return {int(ins.args[0]),int(ins.args[1])}
    return set()


def analyze_liveness(fn:FunctionIR)->Liveness:
    use={}; defs={}
    for b in fn.blocks:
        u=set(); d=set()
        for ins in b.instructions:
            u |= instruction_uses(ins)-d
            if ins.dest is not None: d.add(ins.dest)
        t=b.terminator
        if t.op=="BRANCH" and int(t.args[0]) not in d: u.add(int(t.args[0]))
        elif t.op=="RETURN" and t.args[0] is not None and int(t.args[0]) not in d: u.add(int(t.args[0]))
        use[b.id]=u; defs[b.id]=d
    live_in={b.id:set() for b in fn.blocks}; live_out={b.id:set() for b in fn.blocks}
    changed=True
    while changed:
        changed=False
        for b in reversed(fn.blocks):
            out=set().union(*(live_in[s] for s in b.successors)) if b.successors else set()
            inn=use[b.id] | (out-defs[b.id])
            if out!=live_out[b.id] or inn!=live_in[b.id]:
                live_out[b.id]=out; live_in[b.id]=inn; changed=True
    return Liveness({k:frozenset(v) for k,v in live_in.items()},{k:frozenset(v) for k,v in live_out.items()})
