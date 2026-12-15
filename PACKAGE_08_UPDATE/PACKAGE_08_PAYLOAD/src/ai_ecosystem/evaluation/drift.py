"""Univariate feature and prediction drift diagnostics without hidden persistence."""
from __future__ import annotations
import math


def population_stability_index(reference, current, *, bins=10, epsilon=1e-6):
    if len(reference)<2 or len(current)<2 or bins<2 or epsilon<=0: raise ValueError("invalid PSI inputs")
    ref=[float(x) for x in reference]; cur=[float(x) for x in current]
    if any(not math.isfinite(x) for x in ref+cur): raise ValueError("non-finite drift input")
    ordered=sorted(ref); cuts=[ordered[min(len(ordered)-1,int(i*len(ordered)/bins))] for i in range(1,bins)]
    def dist(values):
        counts=[0]*(len(cuts)+1)
        for v in values:
            idx=0
            while idx<len(cuts) and v>cuts[idx]: idx+=1
            counts[idx]+=1
        return [(c+epsilon)/(len(values)+epsilon*len(counts)) for c in counts]
    a,b=dist(ref),dist(cur)
    return sum((y-x)*math.log(y/x) for x,y in zip(a,b))


def mean_shift(reference, current):
    if len(reference)<2 or len(current)<2: raise ValueError("each sample requires at least two values")
    a=[float(x) for x in reference]; b=[float(x) for x in current]
    if any(not math.isfinite(x) for x in a+b): raise ValueError("non-finite drift input")
    ma=sum(a)/len(a); mb=sum(b)/len(b)
    va=sum((x-ma)**2 for x in a)/(len(a)-1); vb=sum((x-mb)**2 for x in b)/(len(b)-1)
    pooled=math.sqrt((va+vb)/2)
    return {"reference_mean":ma,"current_mean":mb,"standardized_mean_shift":(mb-ma)/pooled if pooled else 0.0,
            "reference_variance":va,"current_variance":vb}


def assess_drift(reference, current, *, psi_warning=0.1, psi_critical=0.25, mean_shift_warning=1.0):
    psi=population_stability_index(reference,current); shift=mean_shift(reference,current)
    level="critical" if psi>=psi_critical else ("warning" if psi>=psi_warning or abs(shift["standardized_mean_shift"])>=mean_shift_warning else "normal")
    return {"psi":psi,**shift,"level":level,"method":"PSI_plus_standardized_mean_shift","thresholds":{"psi_warning":psi_warning,"psi_critical":psi_critical,"mean_shift_warning":mean_shift_warning}}
