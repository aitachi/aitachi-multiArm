"""Replay a saved grasp head in fresh physics with the same fixed path used in training."""
import argparse
import json

import numpy as np
import torch

from .grasp_compare import OUT, network, tensor
from .grasp_rl import GAPS, TASKS, feature
from .run import episode


def load_head(method, seed):
    if method == "rt_token_ppo":
        with np.load(OUT/f"{method}-{seed}.npz") as model:
            weight,bias,actor=(model[k] for k in ("encoder_weight","encoder_bias","actor"))
        def choose(obs):
            code=np.r_[1.,np.tanh(weight@obs+bias)]
            return int((code@actor[0]).argmax())
        return choose
    conditioned=method=="recap_conditioned"
    policy=network(11 if conditioned else 10,3)
    checkpoint=torch.load(OUT/f"{method}-{seed}.pt",map_location="cpu",weights_only=True)
    policy.load_state_dict(checkpoint["actor"])
    policy.eval()
    def choose(obs):
        with torch.inference_mode():
            return int(policy(tensor(np.r_[obs,1.] if conditioned else obs)).argmax())
    return choose


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method",required=True,choices=["discrete_sac","rt_token_ppo","recap_conditioned"])
    parser.add_argument("--task",choices=TASKS,required=True)
    parser.add_argument("--seed",type=int,default=943)
    parser.add_argument("--train-seed",type=int,default=17)
    args=parser.parse_args()
    choose=load_head(args.method,args.train_seed)
    actions=[]
    def grip(phase,forces):
        action=choose(feature(TASKS.index(args.task),phase,actions[0] if phase else 0,forces))
        actions.append(action)
        return GAPS[action]
    row=episode(args.task,args.seed,grasp_policy=grip)
    assert len(actions)==2
    print(json.dumps(dict(**row,method=args.method,train_seed=args.train_seed,actions=actions)))


if __name__=="__main__":
    main()
