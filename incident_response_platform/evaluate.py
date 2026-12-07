import json, statistics, time
from pathlib import Path
from .orchestrator import InvestigationOrchestrator
ROOT=Path(__file__).parent
truth=json.loads((ROOT/"data"/"ground_truth.json").read_text())
def run(mode):
    o=InvestigationOrchestrator(); rows=[]; started=time.perf_counter()
    for iid,expected in truth.items():
        r=o.investigate(iid,mode); rows.append({"id":iid,"correct":r.get("cause")==expected,"citation_correct":r.get("citation_correct",False),"latency_ms":r.get("latency_ms",0)})
    return {"mode":mode,"cases":len(rows),"top1_accuracy":sum(x["correct"] for x in rows)/len(rows),"citation_rate":sum(x["citation_correct"] for x in rows)/len(rows),"mean_latency_ms":round(statistics.mean(x["latency_ms"] for x in rows),2),"elapsed_ms":round((time.perf_counter()-started)*1000,2),"details":rows}
if __name__=="__main__":
    result={m:run(m) for m in ("keyword","single","multi")}; print(json.dumps(result,indent=2)); (ROOT/"evaluation_results.json").write_text(json.dumps(result,indent=2)+"\n")
