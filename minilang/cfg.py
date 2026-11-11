"""CFG validation and stable textual rendering."""
from .tac import BasicBlock, FunctionIR, ModuleIR


class CFGError(ValueError): pass


def successors(term, count):
    if term.op == "JUMP": return (int(term.args[0]),)
    if term.op == "BRANCH": return (int(term.args[1]), int(term.args[2]))
    if term.op == "RETURN" and len(term.args) > 1: return (int(term.args[1]),)
    return ()


def validate_function(fn: FunctionIR) -> None:
    blocks={b.id:b for b in fn.blocks}
    if len(blocks)!=len(fn.blocks) or fn.entry not in blocks or fn.exit not in blocks:
        raise CFGError(f"{fn.name}: invalid or duplicate block id")
    preds={i:set() for i in blocks}; succs={i:set() for i in blocks}
    for b in fn.blocks:
        targets=successors(b.terminator,len(blocks))
        if b.terminator.op=="FALLTHROUGH": targets=(b.id+1,)
        for target in targets:
            if target not in blocks: raise CFGError(f"{fn.name}: block {b.id} targets missing block {target}")
            succs[b.id].add(target); preds[target].add(b.id)
        if b.terminator.op not in ("JUMP","BRANCH","RETURN","TRAP","UNREACHABLE","FALLTHROUGH"):
            raise CFGError(f"{fn.name}: invalid terminator {b.terminator.op}")
        if b.terminator.op=="FALLTHROUGH" and b.id+1 not in blocks:
            raise CFGError(f"{fn.name}: invalid terminator {b.terminator.op}")
    for b in fn.blocks:
        if set(b.successors)!=succs[b.id] or set(b.predecessors)!=preds[b.id]:
            raise CFGError(f"{fn.name}: predecessor/successor mismatch at block {b.id}")
    seen=set(); stack=[fn.entry]
    while stack:
        i=stack.pop()
        if i in seen: continue
        seen.add(i); stack.extend(succs[i]-seen)
    # Unreachable blocks are retained, but never included in reachable analyses.


def validate(module: ModuleIR) -> None:
    for fn in module.functions: validate_function(fn)


def format_ir(module: ModuleIR) -> str:
    lines=[]
    for fn in module.functions:
        lines.append(f"func {fn.name}#{fn.function_index} -> {fn.return_type.value} slots={len(fn.slot_types)}")
        for b in fn.blocks:
            lines.append(f"  b{b.id} (pred={','.join(map(str,b.predecessors))}):")
            for ins in b.instructions:
                lhs=f"v{ins.dest} = " if ins.dest is not None else ""
                lines.append(f"    {lhs}{ins.op} {', '.join(map(str,ins.args))}".rstrip())
            lines.append(f"    {b.terminator.op} {', '.join(map(str,b.terminator.args))}".rstrip())
    return "\n".join(lines)
