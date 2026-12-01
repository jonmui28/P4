"""Evaluate observed-only choices, true-XRD counterfactuals, and exact phase effects."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import t
from threadpoolctl import threadpool_limits

from research_factory import generic_campaign as campaign, tracking
from data import CHECKPOINTS, NB_NAME, ROOT, START_COUNT, load_libraries
from measurement import acquire, fit_prefix
from phase_diagnostics import DIRECTIONS, RADIUS_CAP, phase_errors

PREDICTORS = ("ridge", "matern")
ARMS = (*PREDICTORS, "oracle")


def rank(values,eligible,target):
    return int(np.flatnonzero(eligible[np.lexsort((eligible,-values))] == target)[0])+1


def effects(row, library, phase=None):
    model,eligible,query,incumbent = fit_prefix(library,row["history"])
    if eligible.tolist()!=row["eligible"]:
        raise ValueError("Sealed candidate set differs.")
    actual = model.features.observed(library.spectra[eligible])
    pred = {key:np.asarray(value) for key,value in row["features"].items()}
    arms = {key:acquire(model,eligible,query,value,incumbent)
            for key,value in {**pred,"oracle":actual}.items()}
    if any(arms[key]["choice"]!=row["selected"][key] for key in PREDICTORS):
        raise ValueError("A sealed deployable choice did not reproduce.")
    span = np.ptp(library.y)
    values = library.y[eligible]
    target = int(eligible[np.argmax(values)])
    oracle = arms["oracle"]
    index = {int(candidate):i for i,candidate in enumerate(eligible)}
    result = {"global_best_eligible":int(library.y[target]==library.y.max())}
    for key,arm in arms.items():
        choice = arm["choice"]
        result[f"{key}_regret"] = float(100*(values.max()-library.y[choice])/span)
        result[f"{key}_mean_rank"] = rank(arm["mean"],eligible,target)
        result[f"{key}_ei_rank"] = rank(arm["ei"],eligible,target)
        result[f"{key}_best_eligible_hit"] = int(library.y[choice]==values.max())
        result[f"{key}_global_hit"] = int(library.y[choice]==library.y.max())
        result[f"{key}_choice"] = choice
    for key in PREDICTORS:
        arm = arms[key]
        a,b = index[oracle["choice"]],index[arm["choice"]]
        error = arm["ei"]-oracle["ei"]
        margin = float(oracle["ei"][a]-oracle["ei"][b])
        relative = float(error[b]-error[a])
        advantage = float(arm["ei"][b]-arm["ei"][a])
        if not np.isclose(advantage,relative-margin,rtol=0,atol=1e-12):
            raise ValueError("Ranking reversal identity differs.")
        result[f"{key}_changed_choice"] = int(a!=b)
        result[f"{key}_strict_reversal"] = int(a!=b and advantage>1e-12)
        result[f"{key}_reversal_tie"] = int(a!=b and advantage<=1e-12)
        result[f"{key}_oracle_margin_on_change"] = margin if a!=b else None
        result[f"{key}_relative_ei_error_on_change"] = relative if a!=b else None
        result[f"{key}_structure_rmse"] = float(np.sqrt(np.mean((pred[key]-actual)**2)))
        result[f"oracle_over_{key}"] = result[f"{key}_regret"]-result["oracle_regret"]
    result["ridge_over_matern"] = result["matern_regret"]-result["ridge_regret"]
    if phase is not None:
        alternatives, radius = phase
        result["mean_radius"] = float(np.mean(radius[eligible]))
        result["share_at_radius_cap"] = float(np.mean(radius[eligible]==RADIUS_CAP))
        result["share_zero_perturbation"] = float(np.mean(radius[eligible]==0))
        for key in DIRECTIONS:
            stats = []
            for sign in (1,-1):
                spectra,change = alternatives[key,sign]
                scores = model.features.observed(spectra[eligible])
                arm = acquire(model,eligible,query,scores,incumbent)
                regret = float(100*(values.max()-library.y[arm["choice"]])/span)
                stats.append((float(np.mean(np.abs(change[eligible]))),
                              float(100*np.mean(np.abs(arm["ei"]-oracle["ei"]))/span),
                              regret-result["oracle_regret"],int(arm["choice"]!=oracle["choice"])))
            for metric,value in zip(("absolute_true_change","absolute_ei_change","excess_regret","changed_choice"),
                                    np.mean(stats,axis=0),strict=True):
                result[f"phase_{key}_{metric}"] = float(value)
        for metric in ("absolute_true_change","absolute_ei_change","excess_regret","changed_choice"):
            result[f"phase_sensitive_minus_orthogonal_{metric}"] = (
                result[f"phase_sensitive_{metric}"]-result[f"phase_orthogonal_{metric}"])
    return result


def summarize(rows,experimental):
    units_key = "start" if experimental else "library"
    units = sorted({row[units_key] for row in rows})
    keys = [key for key in rows[0] if key not in ("library","start","checkpoint")
            and not key.endswith("_on_change") and key not in {f"{arm}_choice" for arm in ARMS}]
    stats = {}
    for key in keys:
        vals = np.array([np.mean([row[key] for row in rows if row[units_key]==unit]) for unit in units])
        mean = float(vals.mean())
        radius = float(t.ppf(0.975,len(vals)-1)*vals.std(ddof=1)/np.sqrt(len(vals)))
        stats[key] = {"mean":mean,"ci95":[mean-radius,mean+radius]}
    counts = {key:sum(row[key] for row in rows) for key in
              ("global_best_eligible",*(f"{arm}_{metric}" for arm in ARMS
                                        for metric in ("global_hit","best_eligible_hit")),
               *(f"{arm}_{metric}" for arm in PREDICTORS
                 for metric in ("changed_choice","strict_reversal","reversal_tie")))}
    return {"prefixes":len(rows),"units":len(units),"metrics":stats,"counts":counts}


def evaluate(responses,libraries,seeds,histories):
    if len(responses)!=START_COUNT or {r["start_id"] for r in responses}!=set(range(START_COUNT)):
        raise ValueError("Missing or repeated archived starts.")
    datasets = {"synthetic":[],"nbvmno":[]}
    phase = {name:phase_errors(libraries[name],info) for name,info in seeds.items()}
    for response in sorted(responses,key=lambda row:row["start_id"]):
        start = response["start_id"]
        if set(response["libraries"])!=set(histories[str(start)]):
            raise ValueError("Sealed history groups differ.")
        for name,entries in response["libraries"].items():
            if [row["checkpoint"] for row in entries] != list(CHECKPOINTS):
                raise ValueError("Wrong checkpoints.")
            dataset = "nbvmno" if name==NB_NAME else "synthetic"
            for row in entries:
                if row["history"]!=histories[str(start)][name][:row["checkpoint"]]:
                    raise ValueError("Sealed measured history differs.")
                datasets[dataset].append({"library":name,"start":start,"checkpoint":row["checkpoint"],
                                          **effects(row,libraries[name],phase.get(name))})
    summaries = {}
    for key,rows in datasets.items():
        experimental = key=="nbvmno"
        summaries[key] = summarize(rows,experimental)
        summaries[key]["by_checkpoint"] = {str(n):summarize([r for r in rows if r["checkpoint"]==n],experimental)
                                           for n in CHECKPOINTS}
    metrics = {f"{data}.{key}":values for data,stats in summaries.items() for key,values in stats["metrics"].items()}
    return {"new_acquisitions":0,"physical_measurements":0,"forecast_sets":sum(map(len,datasets.values())),
            "eligible_phase_radius_cap":RADIUS_CAP,"metric_prefix":"structure_mechanism",
            "comparison_csv":"synthetic-prefixes.csv","datasets":summaries,"metrics":metrics},datasets


def main():
    charter = campaign.load_charter(Path(sys.argv[1]),ROOT)
    state = campaign._state(ROOT,charter)
    completed = [event for event in campaign._events(ROOT,charter) if event["type"]=="completed"]
    responses = [json.loads((state/"steps"/f"{e['step']:04d}"/"response.json").read_text()) for e in completed]
    with threadpool_limits(limits=1):
        summary,rows = evaluate(responses,*load_libraries())
    summary["charter_id"] = charter["charter_id"]
    output = state/"summary"
    output.mkdir(exist_ok=True)
    (output/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    for name,data in rows.items():
        with (output/f"{name}-prefixes.csv").open("w",newline="",encoding="utf-8") as stream:
            writer = csv.DictWriter(stream,fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    last=completed[-1]
    client=tracking.recorded_client(ROOT,last["mlflow_tracking_uri"])
    for name,value in summary["metrics"].items():
        client.log_metric(last["mlflow_run_id"],f"structure_mechanism.{name}",value["mean"])
    client.log_artifacts(last["mlflow_run_id"],str(output),artifact_path="campaign_summary")


if __name__=="__main__":
    main()
