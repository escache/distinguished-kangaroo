"""Direct Z3 model: bounded scalar addition, full SHA256 and RIPEMD160."""
import z3
from coincurve import PrivateKey

P=2**256-2**32-977
SHA_K=[int(x,16) for x in '''428a2f98 71374491 b5c0fbcf e9b5dba5 3956c25b 59f111f1 923f82a4 ab1c5ed5 d807aa98 12835b01 243185be 550c7dc3 72be5d74 80deb1fe 9bdc06a7 c19bf174 e49b69c1 efbe4786 0fc19dc6 240ca1cc 2de92c6f 4a7484aa 5cb0a9dc 76f988da 983e5152 a831c66d b00327c8 bf597fc7 c6e00bf3 d5a79147 06ca6351 14292967 27b70a85 2e1b2138 4d2c6dfc 53380d13 650a7354 766a0abb 81c2c92e 92722c85 a2bfe8a1 a81a664b c24b8b70 c76c51a3 d192e819 d6990624 f40e3585 106aa070 19a4c116 1e376c08 2748774c 34b0bcb5 391c0cb3 4ed8aa4a 5b9cca4f 682e6ff3 748f82ee 78a5636f 84c87814 8cc70208 90befffa a4506ceb bef9a3f7 c67178f2'''.split()]
RL=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,7,4,13,1,10,6,15,3,12,0,9,5,2,14,11,8,3,10,14,4,9,15,8,1,2,7,0,6,13,11,5,12,1,9,11,10,0,8,12,4,13,3,7,15,14,5,6,2,4,0,5,9,7,12,2,10,14,1,3,8,11,6,15,13]
RR=[5,14,7,0,9,2,11,4,13,6,15,8,1,10,3,12,6,11,3,7,0,13,5,10,14,15,8,12,4,9,1,2,15,5,1,3,7,14,6,9,11,8,12,2,10,0,4,13,8,6,4,1,3,11,15,0,5,12,2,13,9,7,10,14,12,15,10,4,1,5,8,7,6,2,13,14,0,3,9,11]
SL=[11,14,15,12,5,8,7,9,11,13,14,15,6,7,9,8,7,6,8,13,11,9,7,15,7,12,15,9,11,7,13,12,11,13,6,7,14,9,13,15,14,8,13,6,5,12,7,5,11,12,14,15,14,15,9,8,9,14,5,6,8,6,5,12,9,15,5,11,6,8,13,12,5,12,13,14,11,8,5,6]
SR=[8,9,9,11,13,15,15,5,7,7,8,11,14,14,12,6,9,13,15,7,12,8,9,11,7,7,12,7,6,15,13,11,9,7,15,11,8,6,6,14,12,13,5,14,13,13,7,5,15,5,8,11,14,14,6,14,6,9,12,9,12,5,15,8,8,5,12,9,12,5,14,6,8,13,6,5,15,13,11,11]


class Words:
    def __init__(self,solver=None):self.solver=solver;self.serial=0
    def const(self,x):return x if self.solver is None else z3.BitVecVal(x,32)
    def bind(self,x):
        if self.solver is None:return x&0xffffffff
        x=z3.simplify(x)
        if z3.is_bv_value(x):return x
        v=z3.BitVec('w'+str(self.serial),32);self.serial+=1;self.solver.add(v==x);return v
    def shr(self,x,n):return x>>n if self.solver is None else z3.LShR(x,n)
    def rol(self,x,n):return self.bind((x<<n)|self.shr(x,32-n))
    def ror(self,x,n):return self.rol(x,32-n)


def bytes_of_word(w,little=False,symbolic=False):
    offsets=range(0,32,8) if little else range(24,-1,-8)
    return [z3.Extract(i+7,i,w) if symbolic else (w>>i)&255 for i in offsets]


def packed(data,little=False,symbolic=False):
    data=list(reversed(data)) if little else data
    if symbolic:return z3.Concat(*[z3.BitVecVal(x,8) if isinstance(x,int) else x for x in data])
    return int.from_bytes(bytes(data),'big')


def digest160(pub,solver=None):
    o=Words(solver);symbolic=solver is not None
    assert len(pub)==33
    block=list(pub)+[128]+[0]*22+list((264).to_bytes(8,'big'))
    w=[packed(block[j:j+4],symbolic=symbolic) for j in range(0,64,4)]
    for j in range(16,64):
        a,b=w[j-15],w[j-2]
        s0=o.ror(a,7)^o.ror(a,18)^o.shr(a,3)
        s1=o.ror(b,17)^o.ror(b,19)^o.shr(b,10)
        w.append(o.bind(w[j-16]+s0+w[j-7]+s1))
    initial=[o.const(x) for x in [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]]
    a,b,c,d,e,f,g,h=initial
    for j in range(64):
        s1=o.ror(e,6)^o.ror(e,11)^o.ror(e,25)
        t1=o.bind(h+s1+((e&f)^((~e)&g))+o.const(SHA_K[j])+w[j])
        s0=o.ror(a,2)^o.ror(a,13)^o.ror(a,22)
        t2=o.bind(s0+((a&b)^(a&c)^(b&c)))
        a,b,c,d,e,f,g,h=o.bind(t1+t2),a,b,c,o.bind(d+t1),e,f,g
    sha=[]
    for x,y in zip(initial,[a,b,c,d,e,f,g,h]):sha+=bytes_of_word(o.bind(x+y),symbolic=symbolic)
    block=sha+[128]+[0]*23+list((256).to_bytes(8,'little'))
    w=[packed(block[j:j+4],little=True,symbolic=symbolic) for j in range(0,64,4)]
    init=[o.const(x) for x in [0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]]
    def fn(round,x,y,z):
        return [lambda:x^y^z,lambda:(x&y)|((~x)&z),lambda:(x|(~y))^z,
                lambda:(x&z)|(y&(~z)),lambda:x^(y|(~z))][round]()
    kl=[0,0x5a827999,0x6ed9eba1,0x8f1bbcdc,0xa953fd4e]
    kr=[0x50a28be6,0x5c4dd124,0x6d703ef3,0x7a6d76e9,0]
    a,b,c,d,e=init;aa,bb,cc,dd,ee=init
    for j in range(80):
        q=j//16
        t=o.bind(o.rol(o.bind(a+fn(q,b,c,d)+w[RL[j]]+o.const(kl[q])),SL[j])+e)
        a,b,c,d,e=e,t,b,o.rol(c,10),d
        t=o.bind(o.rol(o.bind(aa+fn(4-q,bb,cc,dd)+w[RR[j]]+o.const(kr[q])),SR[j])+ee)
        aa,bb,cc,dd,ee=ee,t,bb,o.rol(cc,10),dd
    final=[o.bind(init[1]+c+dd),o.bind(init[2]+d+ee),o.bind(init[3]+e+aa),o.bind(init[4]+a+bb),o.bind(init[0]+b+cc)]
    out=[]
    for v in final:out+=bytes_of_word(v,little=True,symbolic=symbolic)
    return out


def point(k):return PrivateKey(k.to_bytes(32,'big')).public_key.point()


def bounded_verifier(start,bits,timeout_ms=100):
    """start must be positive, aligned and greater than every optional addend."""
    assert start>=2**bits and start%(2**bits)==0
    s=z3.Solver();s.set(timeout=timeout_ms)
    offset=z3.BitVec('offset',max(1,bits))
    if bits==0:s.add(offset==0)
    x,y=map(z3.IntVal,point(start))
    for j in range(bits):
        qx,qy=point(2**j);take=z3.Extract(j,j,offset)==1
        nx,ny,lam=z3.Ints(f'x{j} y{j} slope{j}')
        s.add(nx>=0,nx<P,ny>=0,ny<P,lam>=0,lam<P)
        s.add(z3.Implies(take,(lam*(qx-x)-(qy-y))%P==0))
        s.add(z3.Implies(take,nx==(lam*lam-x-qx)%P))
        s.add(z3.Implies(take,ny==(lam*(x-nx)-y)%P))
        s.add(z3.Implies(z3.Not(take),z3.And(nx==x,ny==y,lam==0)))
        x,y=nx,ny
    prefix=z3.If(y%2==0,z3.BitVecVal(2,8),z3.BitVecVal(3,8))
    xb=z3.Int2BV(x,256)
    pub=[prefix]+[z3.Extract(i+7,i,xb) for i in range(248,-1,-8)]
    digest=digest160(pub,s)
    return s,offset,digest
