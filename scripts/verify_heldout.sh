#!/bin/sh
# Run from the repository root. Recompute archived scores without a simulator.
set -eu
cd "$(git rev-parse --show-toplevel)"
manifest=$(sed -n 's/^    "\(results\/[^"]*\)": "\([0-9a-f]*\)".*/\2  \1/p' logs/heldout-audit.json)
test "$(echo "$manifest" | wc -l)" -eq 23
echo "$manifest" | sha256sum -c -
cd results/heldout
awk -F, 'FNR==1{next}
NR==FNR{
 k=$13 SUBSEP $1 SUBSEP $11
 if ($2<11000 || $2>11099 || seen[k,$2]++ || $4!~/^[01]$/) bad=1
 if (($15=="" && $16=="True") != $4) bad=1
 count[k]++; wins[k]+=$4; trials++
 p=$13 SUBSEP $1 SUBSEP $2
 if ($11=="firm") firm[p]=$4
 if ($11=="ppo") ppo[p]=$4
 next
}
{ k=$1 SUBSEP $2 SUBSEP $3
 if (groups[k]++ || count[k]!=100 || $5!=100 || wins[k]!=$4) bad=1
}
END{for(p in firm) mismatch+=firm[p]!=ppo[p]
 print "MuJoCo rows",trials,"groups",length(groups),"paired firm/PPO disagreements",mismatch
 exit (bad || mismatch || length(firm)!=600 || length(ppo)!=600 || trials!=3000 || length(groups)!=30)
}' episodes.csv summary.csv
awk -F, 'NR>1 {sub(/\r$/,""); ok=($6>.8 && $8>-.03 && $8<.03 && $9>-.03 && $9<.03 && $10>-.01 && $10<.01); if(ok!=$11 || seen[$1]++ || $1<11000 || $1>11031) bad=1; wins+=ok; peak+=($7>0)}
END{print "RoboTwin",wins+0,"/",NR-1,"positive lift",peak+0;exit (bad || NR!=33)}' twin-actuated.csv
for f in dojo-actuated.csv dojo-home.csv; do
 awk -F, 'NR>1{sub(/\r$/,""); ok=(($5-$4)>.1);if(ok!=$8 || seen[$1]++ || $1<0 || $1>15 || $2!=11000+$1)bad=1; wins+=ok}
 END{print FILENAME,wins+0,"/",NR-1;exit (bad || NR!=17)}' "$f"
done
awk -F, 'NR>1{if(seen[$1,$2,$3,$4]++)bad=1}END{print "Optimizer updates",NR-1;exit (bad || NR!=1369)}' refit/optimizer.csv
