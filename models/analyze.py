"""Fixed-origin fits and out-of-sample tests for the 1927 to Jones horizontal field."""
import argparse
import json
from pathlib import Path
import numpy as np

from estimation import DisplacementField, MODELS, REF_LENGTH_M, rms, validation_folds

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exploratory", action="store_true",
                        help="Use new observations or split, without comparing with published score targets.")
    check_published = not parser.parse_args().exploratory
    observations = json.loads((HERE / "observations.json").read_text(encoding="utf-8"))
    field = DisplacementField(observations)
    folds = list(validation_folds(observations))
    baseline=json.loads((HERE/"reference.json").read_text())
    baseline_full={"none":[11.387,11.387,11.387],"scale":[11.296,11.563,13.052],
                   "rad":[10.975,11.267,15.197],"aud3":[9.053,9.669,12.852],"rad_aud3":[8.893,9.719,14.379]}
    res={"length_m":REF_LENGTH_M,"wavelength_m":400000.,"observations":observations,"models":[],
         "predictions":[],"fits":[]}
    resultmap={}
    for model in MODELS:
        key,title,p=model[:3]
        zones={}
        accumulator={}
        current=[]
        for scheme,label,train,test in folds:
            confirm=bool(model[3] and key=="full" and scheme!="Leave one out")
            pred,params,trms=field.fit_fixed(model,train,test,confirm=confirm)
            err=field.observed[test]-pred
            score=rms(err)
            accumulator.setdefault(scheme,[]).extend(err.tolist())
            row={"key":key,"scheme":scheme,"label":label,"train_n":len(train),"test_n":len(test),
                 "train_rms":trms,"test_rms":score,**params}
            res["fits"].append(row)
            current.append(row)
            if scheme=="Geographic":
                zones[label]=score
            for i,v in zip(test,pred):
                res["predictions"].append({"key":key,"scheme":scheme,"label":label,"row":int(i),"px":float(v[0]),"py":float(v[1])})
        scores={s:rms(np.asarray(v)) for s,v in accumulator.items()}
        assert all(len(v)==len(observations) for v in accumulator.values())
        halves=[e["test_rms"] for e in current if e["scheme"]=="Balanced"]
        if check_published and key in baseline_full:
            assert np.max(abs(np.array([scores[s] for s in ("Full sample","Leave one out","Geographic")])-baseline_full[key]))<.00055,(key,scores)
        if check_published and key in baseline:
            assert np.max(abs(np.array(halves+[scores["Balanced"]])-baseline[key]))<2e-5,(key,halves,baseline[key])
        if check_published and key=="crw":
            assert np.allclose(halves,[10.630239564802709,7.39254182937979],atol=2e-7)
        res["models"].append({"key":key,"title":title,"p":p,"scores":scores,"halves":halves,"regions":zones})
        resultmap[key]=current
        print(key, "scores",scores,"halves",halves,"full fit",current[0],flush=True)
    for base,big in [("crw","full"),("rad_aud3","full"),("rad_wave","full"),("aud3","crw"),("aud3","rad_aud3")]:
        assert all(b["train_rms"]<=a["train_rms"]+3e-7 for a,b in zip(resultmap[base],resultmap[big])),(base,big)
    (HERE/"results.json").write_text(json.dumps(res,allow_nan=False))



if __name__ == "__main__":
    main()
