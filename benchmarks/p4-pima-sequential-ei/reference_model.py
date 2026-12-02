"""Historical PIMA numerical core extracted from the ungated oracle-ablation runner.

The fit exposes its numerical state for conditional queries at alternative
latent coordinates. The default mean-only computation is unchanged.
Historical source runner SHA-256:
33834b6e98b0d65de7a369db8ce27033b488479b856793a1a6473b4da578441a
"""

import numpy as np
import torch
from torch import nn
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from scipy.optimize import minimize
from scipy.spatial.distance import cdist
from scipy.special import ndtr


PRIOR_MEDIANS = [1.0, 1.0, 1.0, 0.01]


PRIOR_LOG_SD = [1.0, 1.0, 1.0, 1.5]


def rng_for(seed, n, stream):
    return np.random.default_rng(np.random.SeedSequence([int(seed),int(n),int(stream)]))


def standardize(a, train, floor=1e-8):
    m = train.mean(axis=0); sd = np.maximum(train.std(axis=0),floor)
    return (a-m)/sd


def spectra_transform(s, idx):
    # Never accesses spectra outside measured idx.
    v = np.maximum(s[idx],0.0)
    v = np.sqrt(v/np.maximum(v.max(axis=1,keepdims=True),1e-12))
    return standardize(v,v,0.05)


def mlp(dims):
    layers=[]
    for i,(a,b) in enumerate(zip(dims[:-1],dims[1:])):
        layers.append(nn.Linear(a,b))
        if i<len(dims)-2: layers.append(nn.Tanh())
    return nn.Sequential(*layers)


class PIMA(nn.Module):
    def __init__(self,cfg,has_xrd):
        super().__init__(); self.d=cfg['latent_dim']; self.has_xrd=has_xrd
        self.e2=mlp(cfg['x2_encoder']); self.dy=mlp(cfg['y_decoder'])
        # x2 branch modules created first, so their initialization matches across modes.
        self.d2=mlp([self.d,16,16,cfg['x2_dim']])
        if has_xrd:
            self.e1=mlp(cfg['xrd_encoder']); self.d1=mlp([self.d,*cfg['xrd_encoder'][1:-1][::-1],cfg['xrd_dim']])
    def encode(self,net,x):
        mu,lv=net(x).chunk(2,dim=-1)
        return mu,lv.clamp(-6.,3.)
    @staticmethod
    def poe(a,b):
        ma,la=a; mb,lb=b; pa=(-la).exp(); pb=(-lb).exp()
        p=1+pa+pb  # unit Gaussian prior as third expert
        return (pa*ma+pb*mb)/p,-p.log()
    @staticmethod
    def kl(pair):
        m,v=pair; return 0.5*(m.square()+v.exp()-1-v).mean()
    def loss(self,x,s,y,w):
        p2=self.encode(self.e2,x)
        branches={'x2':p2}
        if self.has_xrd:
            p1=self.encode(self.e1,s); branches.update(xrd=p1,joint=self.poe(p2,p1))
        loss_xrd=x.new_tensor(0.); loss_y=x.new_tensor(0.); loss_x2=x.new_tensor(0.); kl=x.new_tensor(0.)
        for name,p in branches.items():
            z=p[0]  # deterministic posterior mean
            loss_x2 += w['x2_from_'+name]*(self.d2(z)-x).square().mean()
            loss_y += w['y_from_'+name]*(self.dy(z)-y).square().mean()
            if self.has_xrd: loss_xrd += w['xrd_from_'+name]*(self.d1(z)-s).square().mean()
            kl += self.kl(p)
        return loss_xrd+loss_x2+loss_y+w['kl_total_multiplier']*kl, loss_xrd, loss_y


def fit_latent(x, s, ystd, idx, method, cfg, seed, epochs, return_all=False):
    has_xrd = method != 'pima_x2_control'
    torch.manual_seed(int(rng_for(seed,len(idx),1).integers(0,2**31-1)))
    xall=standardize(x,x[idx]); xt=torch.tensor(xall,dtype=torch.float32); xx=xt[idx]
    yy=torch.tensor(ystd[:,None],dtype=torch.float32)
    ss=None; perm=None
    if has_xrd:
        v=spectra_transform(s,idx)
        perm=np.arange(len(idx))
        if method=='pima_shuffled_xrd':
            # A fresh, deterministic permutation per measured set, no held-out XRD.
            perm=rng_for(seed,len(idx),2).permutation(len(idx))
        ss=torch.tensor(v[perm],dtype=torch.float32)
    model=PIMA(cfg,has_xrd)
    opt=torch.optim.AdamW(model.parameters(),lr=cfg['learning_rate'],weight_decay=cfg['weight_decay'])
    weights=cfg['loss_weights']; best=float('inf'); state=None; stale=0
    for epoch in range(1,epochs+1):
        opt.zero_grad(set_to_none=True)
        loss,_,_=model.loss(xx,ss,yy,weights)
        if not torch.isfinite(loss): raise FloatingPointError('nonfinite PIMA loss')
        value=float(loss.detach())
        if value<best-cfg['min_delta']:
            best=value; state={k:v.detach().clone() for k,v in model.state_dict().items()}; stale=0
        else: stale+=1
        if stale>=cfg['patience']: break
        loss.backward(); opt.step()
    model.load_state_dict(state); model.eval()
    with torch.no_grad():
        z=model.encode(model.e2,xt)[0].numpy().astype(float)
        _,lx,ly=model.loss(xx,ss,yy,weights)
        agreement=None if not has_xrd else float((model.encode(model.e2,xx)[0]-model.encode(model.e1,ss)[0]).square().mean().sqrt())
    # Oracle encoding is performed ONLY after training. All channel statistics
    # come from the measured spectra, exactly as in the practical model.
    if return_all:
        raw = {'z2':z.copy()}
        if has_xrd:
            all_s = np.maximum(s,0.)
            all_s = np.sqrt(all_s/np.maximum(all_s.max(axis=1,keepdims=True),1e-12))
            st = torch.tensor(standardize(all_s,all_s[idx],0.05),dtype=torch.float32)
            with torch.no_grad():
                a=model.encode(model.e2,xt); b=model.encode(model.e1,st)
                raw['z1']=b[0].numpy().astype(float)
                raw['poe']=model.poe(a,b)[0].numpy().astype(float)
        scaled={k:standardize(v,v[idx],0.05) for k,v in raw.items()}
        # For a fixed-GP substitution use the composition pathway's scaler,
        # not the independently standardized oracle pathway.
        matched={k:standardize(v,raw['z2'][idx],0.05) for k,v in raw.items()}
    z=standardize(z,z[idx],0.05)
    meta={'PIMAEpochs':epoch,'PIMABestLoss':best,'PIMALossXRD':float(lx) if has_xrd else None,'PIMALossY':float(ly),
          'LatentAgreementRMSE':agreement,'XRDSourceIndices0':None if perm is None else ' '.join(map(str,idx[perm])),
          'XRDPairingFraction':None if perm is None else float(np.mean(perm==np.arange(len(idx))))}
    if return_all: return scaled,matched,meta
    return z,meta


def gp_predict(x,z,idx,unobs,ys,seed,restarts,*,return_fit=False):
    # Isotropic Matern-1/2 within each block, separate block length scales.
    # Standardize using measured rows only. GP observations are standardized y.
    x=standardize(x,x[idx]); blocks=[x] if z is None else [x,z]
    dtrain=[cdist(b[idx],b[idx],'sqeuclidean') for b in blocks]
    dquery=[cdist(b[idx],b[unobs],'sqeuclidean') for b in blocks]
    n=len(idx); nb=len(blocks); inds=[0,1,3] if nb==1 else [0,1,2,3]
    prior=np.log(np.array(PRIOR_MEDIANS)[inds]); psd=np.array(PRIOR_LOG_SD)[inds]
    bounds=[(-6,6)]+[(-5,5)]*nb+[(-13,0)]
    eye=np.eye(n)
    def cov(theta,ds):
        amp=np.exp(theta[0]); terms=[d*np.exp(-2*l) for d,l in zip(ds,theta[1:-1])]
        r=np.sqrt(np.maximum(sum(terms),0.)); return amp*np.exp(-r),r,terms
    def obj(theta):
        k,r,terms=cov(theta,dtrain); noise=np.exp(theta[-1]); K=k+(noise+1e-8)*eye
        try: cf=cho_factor(K,lower=True,check_finite=False); a=cho_solve(cf,ys,check_finite=False)
        except np.linalg.LinAlgError: return 1e30,np.zeros_like(theta)
        inv=cho_solve(cf,eye,check_finite=False); B=inv-np.outer(a,a)
        value=.5*ys@a+np.log(np.diag(cf[0])).sum()+.5*np.sum(((theta-prior)/psd)**2)
        grads=[.5*np.sum(B*k)]
        for term in terms:
            dr=np.divide(term,r,out=np.zeros_like(r),where=r>0)
            grads.append(.5*np.sum(B*k*dr))
        grads.append(.5*noise*np.trace(B))
        return float(value),np.asarray(grads)+(theta-prior)/psd**2
    rng=rng_for(seed,n,3 if z is None else 4)
    starts=[prior]+[np.array([rng.uniform(a,b) for a,b in bounds]) for _ in range(restarts)]
    best=None
    for start in starts:
        res=minimize(obj,start,jac=True,bounds=bounds,method='L-BFGS-B',options={'maxiter':150,'ftol':1e-9})
        if np.isfinite(res.fun) and res.fun<1e29 and (best is None or res.fun<best.fun): best=res
    if best is None: raise RuntimeError('All MAP GP fits failed')
    theta=best.x; k,_,_=cov(theta,dtrain); kq,_,_=cov(theta,dquery)
    cf=cho_factor(k+(np.exp(theta[-1])+1e-8)*eye,lower=True,check_finite=False)
    mu=kq.T@cho_solve(cf,ys,check_finite=False)
    v=solve_triangular(cf[0],kq,lower=True,check_finite=False)
    std=np.sqrt(np.maximum(np.exp(theta[0])-np.sum(v*v,axis=0),0)) # latent function uncertainty
    delta=mu-ys.max(); a=np.divide(delta,std,out=np.zeros_like(delta),where=std>1e-12)
    ei=np.where(std>1e-12,delta*ndtr(a)+std*np.exp(-.5*a*a)/np.sqrt(2*np.pi),np.maximum(delta,0))
    result = np.maximum(ei,0),mu,std,theta.tolist(),bool(best.success)
    if return_fit:
        return result, (theta, cf, cho_solve(cf,ys,check_finite=False), dquery[0], z[idx], ys.max())
    return result
