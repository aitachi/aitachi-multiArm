"""Discrete SAC, improvement-conditioned cloning and learned-token PPO on the finite grasp tree."""
import csv
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .grasp_rl import Policy, TASKS, TEST, TRAIN, feature, fit

OUT = Path("results/tabletop/grasp_compare")


def tensor(values):
    return torch.as_tensor(np.asarray(values), dtype=torch.float32)


def network(width, outputs):
    return nn.Sequential(nn.Linear(width, 32), nn.Tanh(), nn.Linear(32, outputs))


def transitions(data):
    # One transition per unique physical prefix, nine terminal branches per placement.
    rows = []
    for t in range(3):
        for s in TRAIN:
            first_state = feature(t, 0, 0, [0, 0])
            for a in range(3):
                prefix = data[t,s,a,0]
                contact = feature(t, 1, a, [prefix["left_N"], prefix["right_N"]])
                rows.append((first_state, a, 0., contact, 0.))
                for b in range(3):
                    r = data[t,s,a,b]
                    rows.append((contact,b,r["success"]-.012*r["peak_contact_depth_mm"],contact,1.))
    x, a, r, nxt, done = zip(*rows)
    return tensor(x),torch.tensor(a),tensor(r),tensor(nxt),tensor(done)


def train_neural(method, seed, batch, log):
    import copy
    torch.manual_seed(seed)
    x,a,r,nxt,done = batch
    recap = method=="recap_conditioned"
    actor=network(11 if recap else 10,3)
    policy_opt=torch.optim.Adam(actor.parameters(),lr=.003)
    if recap:
        # Uniform branch behavior gives an exact empirical two-step return at the first decision.
        returns=r.clone()
        for i in torch.where(done==0)[0].tolist():
            returns[i]=r[i+1:i+4].mean()
        value=network(10,1)
        value_opt=torch.optim.Adam(value.parameters(),lr=.003)
    else:
        critics=nn.ModuleList([network(10,3),network(10,3)])
        targets=copy.deepcopy(critics)
        critic_opt=torch.optim.Adam(critics.parameters(),lr=.003)
    for step in range(1,153):
        idx=torch.randint(len(x),(48,))
        if recap:
            with torch.no_grad():
                improved=(returns[idx]>value(x[idx]).flatten()).float()
            critic_loss=F.mse_loss(value(x[idx]).flatten(),returns[idx])
            value_opt.zero_grad(); critic_loss.backward(); value_opt.step()
            conditioned=torch.cat((x[idx],improved[:,None]),dim=1)
            actor_loss=F.cross_entropy(actor(conditioned),a[idx])
        else:
            # Exact expectation over the three categorical actions; terminal rewards do not bootstrap.
            with torch.no_grad():
                log_pi=actor(nxt[idx]).log_softmax(1)
                soft_v=(log_pi.exp()*(torch.minimum(*(q(nxt[idx]) for q in targets))-.08*log_pi)).sum(1)
                target=r[idx]+(1-done[idx])*soft_v
            critic_loss=sum(F.mse_loss(q(x[idx]).gather(1,a[idx,None]).flatten(),target) for q in critics)
            critic_opt.zero_grad(); critic_loss.backward(); critic_opt.step()
            log_pi=actor(x[idx]).log_softmax(1)
            with torch.no_grad():
                low=torch.minimum(*(q(x[idx]) for q in critics))
                for target_net,live in zip(targets,critics):
                    for dst,src in zip(target_net.parameters(),live.parameters()):
                        dst.lerp_(src,.02)
            actor_loss=(log_pi.exp()*(.08*log_pi-low)).sum(1).mean()
        policy_opt.zero_grad(); actor_loss.backward(); policy_opt.step()
        log.append([method,seed,step,float(actor_loss.detach()),float(critic_loss.detach()),""])
    torch.save({"actor":actor.state_dict(),"auxiliary":(value if recap else critics).state_dict()},OUT/f"{method}-{seed}.pt")
    def choose(obs,phase):
        with torch.no_grad():
            return int(actor(tensor(np.r_[obs,1.] if recap else obs)).argmax())
    return choose


def train_token(seed,data,batch,log):
    torch.manual_seed(seed)
    x=batch[0]
    encoder=nn.Sequential(nn.Linear(10,5),nn.Tanh())
    decoder=nn.Linear(5,10)
    opt=torch.optim.Adam([*encoder.parameters(),*decoder.parameters()],lr=.01)
    for step in range(1,153):
        sample=x[torch.randint(len(x),(48,))]
        loss=F.mse_loss(decoder(encoder(sample)),sample)
        opt.zero_grad(); loss.backward(); opt.step()
        log.append(["rt_token_ppo",seed,step,"","",float(loss.detach())])
    weight,bias=(p.detach().numpy() for p in encoder[0].parameters())
    class TokenPolicy(Policy):
        def encode(self,obs,phase):
            return np.r_[1.,np.tanh(weight@obs+bias)],0
    policy=TokenPolicy("rt_token_ppo",seed,(None,None))
    def record(epoch,samples,updates,pi):
        for update in updates:
            log.append(["rt_token_ppo",seed,(epoch-1)*4+update["inner"],update["actor_loss"],update["critic_mse"],""])
    fit(data,"rt_token_ppo",seed,(None,None),observer=record,policy=policy)
    np.savez(OUT/f"rt_token_ppo-{seed}.npz",encoder_weight=weight,encoder_bias=bias,actor=policy.actor,critic=policy.critic)
    return lambda obs,phase: policy.take(obs,phase,False)[0]


def main():
    torch.set_num_threads(1)
    OUT.mkdir(exist_ok=True,parents=True)
    data={}
    with Path("results/tabletop/grasp_rl/physics.csv").open() as f:
        for row in csv.DictReader(f):
            key=TASKS.index(row["task"]),int(row["seed"]),int(row["first"]),int(row["second"])
            if key in data:
                raise ValueError(f"duplicate branch {key}")
            data[key]={k:float(row[k]) for k in ("left_N","right_N","success","peak_contact_depth_mm")}
    assert len(data)==378
    batch=transitions(data)
    log=[]
    with (OUT/"scores.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("method","train_seed","task","seed","first","second","success","peak_contact_depth_mm"))
        for method in ("rt_token_ppo","recap_conditioned","discrete_sac"):
            for seed in (17,29,43):
                choose=train_token(seed,data,batch,log) if method=="rt_token_ppo" else train_neural(method,seed,batch,log)
                for t,task in enumerate(TASKS):
                    for s in TEST:
                        a=choose(feature(t,0,0,[0,0]),0)
                        prefix=data[t,s,a,0]
                        b=choose(feature(t,1,a,[prefix["left_N"],prefix["right_N"]]),1)
                        row=data[t,s,a,b]
                        writer.writerow((method,seed,task,s,a,b,int(row["success"]),row["peak_contact_depth_mm"]))
    with (OUT/"updates.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("method","train_seed","step","actor_loss","critic_loss","reconstruction_mse"))
        writer.writerows(log)


if __name__=="__main__":
    main()
