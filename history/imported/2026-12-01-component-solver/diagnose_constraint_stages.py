"""Matched one-bit diagnostics across all 83 known puzzle records."""
import gc
import hashlib
import json
import sys
import time
from pathlib import Path
import z3
from coincurve import PrivateKey
from symbolic_bitcoin_verifier import P,point,digest160
from check_puzzle71_candidates import decode_address,key_hash
from root_domain_check import icbrt
from run_component_search_native import scan

TIMEOUT_MS=1000


def curve_model(start,bits):
    solver=z3.Solver();solver.set(timeout=TIMEOUT_MS)
    offset=z3.BitVec('offset',1)
    if bits==0:solver.add(offset==0)
    x,y=map(z3.IntVal,point(start))
    for j in range(bits):
        qx,qy=point(2**j);take=z3.Extract(j,j,offset)==1
        nx,ny,lam=z3.Ints(f'x{j} y{j} slope{j}')
        solver.add(nx>=0,nx<P,ny>=0,ny<P,lam>=0,lam<P)
        solver.add(z3.Implies(take,(lam*(qx-x)-(qy-y))%P==0),
                   z3.Implies(take,nx==(lam*lam-x-qx)%P),
                   z3.Implies(take,ny==(lam*(x-nx)-y)%P),
                   z3.Implies(z3.Not(take),z3.And(nx==x,ny==y,lam==0)))
        x,y=nx,ny
    return solver,offset,x,y


def public_bytes(x,y):
    prefix=z3.If(y%2==0,z3.BitVecVal(2,8),z3.BitVecVal(3,8))
    xb=z3.Int2BV(x,256)
    return [prefix]+[z3.Extract(i+7,i,xb) for i in range(248,-1,-8)]


def add_components(solver,key,start,end):
    a,b=icbrt(start),icbrt(end)
    r=z3.IntVal(a) if a==b else z3.Int('R')
    c,e,f=z3.Ints('C E F')
    solver.add(r>=a,r<=b,key>=r**3,key<(r+1)**3,c>=0,e>=0,e<r,f>=0,f<r,
               key==r**3+c*r*r+e*r+f)


def native_hash(pub):
    return hashlib.new('ripemd160',hashlib.sha256(pub).digest()).digest()


def run_case(row,mode):
    k=int(row['key_hex'],16);bits=min(1,k.bit_length()-1)
    start=(k>>bits)<<bits;end=start+2**bits-1
    target=decode_address(row['address']);expected_point=point(k)
    begin=time.perf_counter()
    hash_pair=None
    if mode=='hash_only':
        # These are supplied possible public keys. No target hash table is built.
        hash_pair=[PrivateKey(v.to_bytes(32,'big')).public_key.format(compressed=True) for v in range(start,end+1)]
        solver=z3.Solver();solver.set(timeout=TIMEOUT_MS)
        offset=z3.BitVec('offset',1)
        if bits==0:
            solver.add(offset==0);pub=[z3.BitVecVal(b,8) for b in hash_pair[0]]
        else:
            pub=[z3.If(offset==0,z3.BitVecVal(a,8),z3.BitVecVal(b,8)) for a,b in zip(*hash_pair)]
        digest=digest160(pub,solver)
        solver.add(*[x==z3.BitVecVal(y,8) for x,y in zip(digest,target)])
    else:
        solver,offset,x,y=curve_model(start,bits)
        if mode=='curve_only':
            solver.add(x==expected_point[0],y==expected_point[1])
        else:
            digest=digest160(public_bytes(x,y),solver)
            solver.add(*[x==z3.BitVecVal(y,8) for x,y in zip(digest,target)])
            if mode=='combined_with_components':
                add_components(solver,start+z3.BV2Int(offset),start,end)
    build=time.perf_counter()-begin
    begin=time.perf_counter();status=solver.check();elapsed=time.perf_counter()-begin
    reason=solver.reason_unknown() if status==z3.unknown else None
    recovered=None
    if status==z3.sat:
        recovered=start+solver.model().eval(offset,model_completion=True).as_long()
        assert start<=recovered<=end and recovered==k and key_hash(recovered)==target
    assert status!=z3.unsat,'Known witness contradicted by encoding'
    begin=time.perf_counter()
    if mode=='curve_only':
        hit=next(v for v in range(start,end+1) if point(v)==expected_point)
    elif mode=='hash_only':
        hit=start+next(j for j,pub in enumerate(hash_pair) if native_hash(pub)==target)
    else:
        hit=start+scan(start,end-start+1,target)
    native=time.perf_counter()-begin;assert hit==k
    return dict(index=row['index'],mode=mode,unknown_bits=bits,candidates=2**bits,
                status=str(status),unknown_reason=reason,build_seconds=build,
                solve_seconds=elapsed,native_seconds=native,
                constraint_count=len(solver.assertions()),recovered_key=recovered)


out=Path(sys.argv[1]);rows=json.loads(Path('known_solved_keys.json').read_text())['rows']
assert len(rows)==83
for row in rows:
    assert key_hash(int(row['key_hex'],16))==decode_address(row['address'])
results=[]
modes=['curve_only','hash_only','combined_without_components','combined_with_components']
with (out/'progress.jsonl').open('w') as log:
    for row in rows:
        for mode in modes:
            result=run_case(row,mode);results.append(result)
            log.write(json.dumps(result)+'\n');log.flush()
            print(json.dumps(dict(completed=len(results),index=row['index'],mode=mode,status=result['status'])),flush=True)
            gc.collect()
summary={}
for mode in modes:
    selected=[r for r in results if r['mode']==mode]
    summary[mode]=dict(cases=len(selected),sat=sum(r['status']=='sat' for r in selected),
                       unknown=sum(r['status']=='unknown' for r in selected),
                       build_seconds=sum(r['build_seconds'] for r in selected),
                       solve_seconds=sum(r['solve_seconds'] for r in selected),
                       native_seconds=sum(r['native_seconds'] for r in selected))
paired=[]
for row in rows:
    selected={r['mode']:r for r in results if r['index']==row['index']}
    a,b=selected[modes[2]],selected[modes[3]]
    paired.append(dict(index=row['index'],without_status=a['status'],with_status=b['status'],
                       without_solve=a['solve_seconds'],with_solve=b['solve_seconds']))
report=dict(status='completed',records_used=83,cases=len(results),timeout_ms=TIMEOUT_MS,
            summary=summary,component_comparison=paired,results=results,
            limitations=['Only zero or one unknown bit: diagnostic, not full-range recovery',
                        'Curve-only tests are given a public key unavailable for puzzle 71',
                        'Hash-only tests are given both possible public keys; precomputation included in build time',
                        'Timeout is not UNSAT or evidence of general impossibility',
                        'Single sequential runs: timings are not repeated statistical performance estimates',
                        'Same generic mixed-integer/bit-vector curve encoding as the initial prototype'])
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
