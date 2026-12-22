"""Compare exported browser inference with Python over the entire held-out fold."""

import json
import subprocess

import numpy as np

from app import Forecast, Policy, Review, forecast, frame, model, policy, sentiment


def check():
    args = [
        dict(store=i, stock=n, promotion=p)
        for i in range(1, 13)
        for n in (0, 60, 90, 300)
        for p in (False, True)
    ]
    reviews = [
        "The product was good but delivery was terrible",
        "Very fresh milk",
        "Worst service ever",
    ]
    rules = [
        dict(store=i, stock=45, lead_days=3, review_days=1, in_transit=12, service=0.95)
        for i in range(1, 13)
    ]
    f = frame("predictions")
    x = f[model("features")].values.tolist()
    js = """const fs=require('node:fs'),vm=require('node:vm')
const ctx=vm.createContext({})
const bundle=vm.runInContext(fs.readFileSync('dist/assets/data.js','utf8')+';stockData',ctx)
const calc=require('./browser.js')(bundle)
const test=JSON.parse(fs.readFileSync(0,'utf8'))
;(async function(){const result=[]
for(const [method,rows] of Object.entries(test))result.push(await Promise.all(rows.map(a=>calc(method,a))))
console.log(JSON.stringify(result))})()"""
    inputs = {
        "forecast": args,
        "sentiment": [dict(review=r) for r in reviews],
        "inventory": rules,
        "features": x,
    }
    answers = json.loads(
        subprocess.check_output(["node", "-e", js], input=json.dumps(inputs).encode())
    )
    for a, r in zip(args, answers[0], strict=True):
        expected = forecast(Forecast(**a))
        assert all(expected[k] == r[k] for k in ("forecast", "risk", "gap", "day")), (
            expected,
            r,
        )
    for a, r in zip(reviews, answers[1], strict=True):
        expected = sentiment(Review(review=a))
        assert expected["label"] == r["label"]
        assert (
            max(
                abs(expected["probabilities"][k] - v)
                for k, v in r["probabilities"].items()
            )
            < 1.0e-9
        )
    for a, r in zip(rules, answers[2], strict=True):
        e = policy(Policy(**a))
        assert all(
            e[k] == r[k]
            for k in ("order_quantity", "safety_stock", "target", "reorder_point")
        )
    delta = float(np.max(np.abs(np.array(answers[3]) - f.predicted_demand)))
    assert delta < 1.0e-8, delta
    print(
        "PASS",
        len(x),
        "forecasts, maximum absolute error",
        delta,
        len(args),
        "next-day scenarios,",
        len(reviews),
        "review classifiers,",
        len(rules),
        "order policies",
    )


if __name__ == "__main__":
    check()
