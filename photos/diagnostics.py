"""Post-hoc sensitivity analysis and pairing checks for the frozen run."""
from statistics import mean
import json
from run import HERE, score

data = score.read(HERE/"results.json")
score.use_photos()
summary = score.report(data["rows"])
if summary != data["summary"]:
    raise ValueError("Summary differs from the paired rows")

def metrics(row):
    return [row["judgments"][j]["score"] for j in score.JUDGES] + [
        row["judgments"]["primary"]["ratings"]["Prompt Compliance"]
    ] + [row["pixels"][k] for k in ("psnr","ssim","ssim_masked","unchanged")]


def paired(exclude=()):
    raw = [r for r in data["rows"] if r["id"] not in exclude]
    arms = {a: {r["id"]: metrics(r) for r in raw if r["arm"] == a} for a in score.ARMS}
    ids = sorted(arms["direct"])
    if set(ids) != set(arms["code"]):
        raise ValueError("Unpaired outputs")
    result = {}
    for i, key in enumerate(["primary","second","compliance","psnr","ssim","ssim_masked","unchanged"]):
        direct, code = ([arms[a][k][i] for k in ids] for a in score.ARMS)
        result[key] = dict(n=len(ids),direct=mean(direct),code=mean(code),
                           code_wins=sum(c>d for c,d in zip(code,direct)),
                           ties=sum(c==d for c,d in zip(code,direct)))
    return result


if __name__ == "__main__":
    print(json.dumps(dict(all=paired(), without_two_questionable_masks=paired({"ie-539","ie-1140"})),
                     ensure_ascii=False,indent=2))
