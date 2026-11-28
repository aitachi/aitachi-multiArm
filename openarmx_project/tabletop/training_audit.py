"""Re-fit controllers, record optimizer updates, then reload them in fresh RGB MuJoCo episodes."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import mujoco
import numpy as np
from . import language
from .grasp_rl import GAPS, TASKS, TRAIN, Policy, feature, fit
from .run import episode

SEEDS=(17,29,43)
METHODS=("ppo","pca_token","routed_token")
FRESH=range(2210,2214)
VALID=range(710,718)

def write_csv(path, rows):
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def watermark():
    return datetime.now(timezone.utc).isoformat()

def fit_language(out):
    valid_x, valid_y=language.examples(VALID)
    metrics=[]
    for n in (1,4,16,32):
        path=out/f"vla-{n}.npz"
        seeds=range(40,40+n)
        start=time.perf_counter()
        language.train(path,seeds)
        elapsed=time.perf_counter()-start
        with np.load(path) as checkpoint:
            w=checkpoint["weights"]
        for split,(x,y) in {"train":language.examples(seeds),"validation":(valid_x,valid_y)}.items():
            error=x@w-y
            metrics.append(dict(placements_per_task=n,split=split,rows=len(x),fit_s=elapsed,
                                position_rmse_mm=1000*np.sqrt(np.mean(error[:,[0,1,2,4,5,6]]**2)),
                                grip_rmse_mm=1000*np.sqrt(np.mean(error[:,[3,7]]**2)),
                                stop_accuracy=np.mean(((x@w)[:,-1]>.5)==(y[:,-1]>.5)),
                                ridge_objective_sum=np.sum(error**2)+1e-8*np.sum(w**2) if split=="train" else ""))
    write_csv(out/"vla-fit.csv",metrics)

def learn(out,cache):
    data={}; obs=[]
    with cache.open() as f:
        for r in csv.DictReader(f):
            s=int(r["seed"])
            if s not in TRAIN:continue
            t=TASKS.index(r["task"]);a=int(r["first"]);b=int(r["second"])
            key=(t,s,a,b)
            if key in data:raise ValueError("duplicate training branch")
            data[key]={k:float(r[k]) for k in ("left_N","right_N","success","peak_contact_depth_mm")}
            if b==0:
                obs.extend([feature(t,0,0,[0,0]),feature(t,1,a,[data[key]["left_N"],data[key]["right_N"]])])
    assert len(data)==3*len(TRAIN)*9
    for (t,s,a,b),r in data.items():
        assert all(abs(r[k]-data[t,s,a,0][k])<1e-6 for k in ("left_N","right_N"))
    x=np.asarray(obs);center=x.mean(0)
    _,singular,vt=np.linalg.svd(x-center,full_matrices=False)
    axes=vt[:5].T
    (out/"token-fit.json").write_text(json.dumps(dict(training_rows=len(x), input_dim=x.shape[1],token_dim=5,
         singular_values=singular.tolist(), explained_fraction=float(sum(singular[:5]**2)/sum(singular**2)),
         reconstruction_mse=float(np.mean(((x-center)@axes@axes.T+center-x)**2))),indent=2))
    steps=[]; epochs=[]
    with gzip.open(out/"sampled-episodes.jsonl.gz","wt") as stream:
        for method in METHODS:
            for seed in SEEDS:
                started=time.perf_counter()
                def capture(epoch,samples,updates,pi):
                    key=dict(method=method,train_seed=seed,epoch=epoch)
                    for index,sample in enumerate(samples):
                        stream.write(json.dumps(dict(**key,index=index,**sample))+"\n")
                    steps.extend(dict(**key,**u) for u in updates)
                    epochs.append(dict(**key,episodes=len(samples),time_s=time.perf_counter()-started,
                                       success_rate=np.mean([r["success"] for r in samples]),
                                       reward=np.mean([r["reward"] for r in samples]),
                                       mean_depth_mm=np.mean([r["depth_mm"] for r in samples]),
                                       actor_norm=np.linalg.norm(pi.actor),critic_norm=np.linalg.norm(pi.critic)))
                pi,_=fit(data,method,seed,(center,axes),capture)
                np.savez(out/f"{method}-{seed}.npz",actor=pi.actor,critic=pi.critic,center=center,axes=axes)
    write_csv(out/"optimizer.csv",steps);write_csv(out/"epochs.csv",epochs)

def fresh(case):
    out,task,condition,placement,method,seed=case
    t=TASKS.index(task); actions=[];details={}
    word=next(word for word,task_name in language.COMMANDS.items() if task_name==task)
    with np.load(out/"vla-32.npz") as f:w=f["weights"]
    if method in METHODS:
        with np.load(out/f"{method}-{seed}.npz") as f:
            pi=Policy(method,seed,(f["center"],f["axes"]));pi.actor=f["actor"];pi.critic=f["critic"]
    def choose(phase,forces):
        if method in METHODS:
            a,record=pi.take(feature(t,phase,actions[0]["action"] if phase else 0,forces),phase,False)
            probability=record[3]
        else:
            a=0 if method!="loose" else 2
            probability=1.
        actions.append(dict(phase=phase,action=a,probability=probability,forces_N=forces.tolist()))
        return GAPS[a]
    start=time.perf_counter()
    row=episode(task,placement,camera=True,planner=lambda x:language.plan(w, None if method=="masked" else word,x),
                grasp_policy=choose,offset_adjust=.020 if condition=="bias20" else 0,diagnostics=details)
    if method!="masked":
        assert len(actions)==2
        pinch=next(r for r in details["commands"] if r["stage"]=="pinch")
        assert abs(pinch["left_gap_m"]-GAPS[actions[0]["action"]])<1e-8
    row.update(method=method,train_seed=seed,condition=condition,wall_s=time.perf_counter()-start,
               missing=" ".join(details["missing_events"]),terminal_passed=details["terminal_passed"],sim_s=details["sim_s"])
    return row,dict(task=task,placement=placement,method=method,train_seed=seed,condition=condition,actions=actions,**details)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("results/audit_v2/tabletop"))
    p.add_argument("--workers",type=int,default=2)
    args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    cache=Path("results/tabletop/grasp_rl/physics.csv")
    start=watermark()
    fit_language(out);learn(out,cache)
    cases=[(out,task,c,s,m,seed) for s in FRESH for task in TASKS for c in ("nominal","bias20")
           for m in ("firm","loose","masked",*METHODS) for seed in (SEEDS if m in METHODS else (0,))]
    rows=[]
    with ProcessPoolExecutor(args.workers) as pool,gzip.open(out/"rollout-traces.jsonl.gz","wt") as stream:
        for row,trace in pool.map(fresh,cases):
            rows.append(row);stream.write(json.dumps(trace)+"\n")
    write_csv(out/"fresh-eval.csv",rows)
    meta=dict(started_utc=start,finished_utc=watermark(),parent_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
              python=platform.python_version(),platform=platform.platform(),numpy=np.__version__,mujoco=mujoco.__version__,
              gl=os.environ.get("MUJOCO_GL"),blas_threads=os.environ.get("OPENBLAS_NUM_THREADS"),workers=args.workers,
              physics_train_seeds=list(TRAIN),vla_full_train=list(range(40,72)),vla_validation=list(VALID),
              fresh_eval_seeds=list(FRESH),policy_seeds=SEEDS,cache_sha256=digest(cache),
              source_sha256={p.name:digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
              artifact_sha256={p.name:digest(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!="manifest.json"})
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n")
if __name__=="__main__":main()
