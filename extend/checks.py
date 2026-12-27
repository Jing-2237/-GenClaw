"""Supplementary checks. These do not select images or alter either primary score."""
from statistics import mean
import numpy as np
from PIL import Image
from extend.run import ROOT, BASE, HERE, score, validate
from extend.stats import _intervals, _pairs, _summarize
from study.evaluate import write


def balloon():
    """How much preservation error is above the top of the original yacht mask?"""
    validate()
    item = score.manifest()["ie-586"]
    with Image.open(ROOT/item["source"]) as im:
        src = np.asarray(im.convert("RGB"), dtype=np.float32)/255
        size = im.size
    with Image.open(ROOT/item["meta"]["mask"]) as m:
        keep = np.asarray(m.convert("L"))>128
        if m.size != size:
            keep = np.asarray(Image.fromarray(keep).resize(size,Image.Resampling.NEAREST))
    top = int(np.where(~keep)[0].min())
    result = {"first_excluded_row":top,"height":size[1]}
    for arm in ("direct","code"):
        with Image.open(BASE/arm/"ie-586.png") as img:
            rgb = img.convert("RGB")
            if img.size != size:
                edited = np.asarray(rgb.resize(size,Image.Resampling.BILINEAR))/255
            else:
                edited = np.asarray(rgb,dtype=np.float32)/255
        errors = ((src-edited)**2).sum(axis=2)*keep
        result[arm] = dict(above_fraction=float(errors[:top].sum()/errors.sum()),
                           error_above=float(errors[:top].sum()),error_total=float(errors.sum()))
    return result


def other_checks():
    old = score.read(ROOT/"photos/results.json")["rows"]
    new = score.read(HERE/"results.json")["rows"]
    controls = score.read(HERE/"ablation.json")["rows"]
    indexed = {r["id"]:r["pixels"] for r in new if r["arm"]=="code"}
    if len(controls)!=42 or {r["id"] for r in controls}!=set(indexed):
        raise ValueError("Missing controls")
    for r in controls:
        if indexed[r["id"]]!=r["masked"]:
            raise ValueError("Unexpected pixel score")
    deltas = np.array([[r["masked"][m]-r["unmasked"][m] for m in ("psnr","ssim_masked")] for r in controls])
    direct = {r["id"]:r["pixels"] for r in new if r["arm"]=="direct"}
    gaps = {k:indexed[k]["psnr"]-direct[k]["psnr"] for k in indexed}
    capped = {k for k in gaps if max(indexed[k]["psnr"],direct[k]["psnr"])==100}
    drop={"ie-539","ie-1140","ie-511"}
    def subset(rows, excluded):
        return _summarize(_pairs([r for r in rows if r["id"] not in excluded]))["metrics"]
    return dict(
        balloon=balloon(),
        capped=sorted(capped),median_psnr_gain=float(np.median(list(gaps.values()))),
        psnr_gain_without_capped=mean(v for k,v in gaps.items() if k not in capped),
        control_psnr_gain_without_capped=mean(d[0] for r,d in zip(controls,deltas) if r["id"] not in capped),
        new_category_primary={c:subset([r for r in new if r["category"]==c],set())["primary"]
                              for c in ("adjust","remove","replace")},
        paired_control_ci95=dict(zip(("psnr","ssim_masked"),_intervals(deltas).tolist())),
        excluded_mask_issues=sorted(drop),combined_without_three=subset(old+new,drop),
        new_without_cables=subset(new,drop),
        new_excluding_replacements=subset([r for r in new if r["category"]!="replace"],set()),
        new_mean_unchanged={arm:mean(r["pixels"]["unchanged"] for r in new if r["arm"]==arm)
                            for arm in ("direct","code")})


if __name__=="__main__":
    write(HERE/"checks.json",other_checks())
