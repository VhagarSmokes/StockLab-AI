"""Export a static demo with portable fitted models. No operator documents or pickle files."""

from pathlib import Path
from statistics import NormalDist
import sys, json, shutil
from app import ready, model, _dashboard


def tree(t):
    f = t.tree_
    return [
        [
            int(f.feature[i]),
            float(f.threshold[i]),
            int(f.children_left[i]),
            int(f.children_right[i]),
        ]
        if f.children_left[i] >= 0
        else [float(f.value[i, 0, 0])]
        for i in range(f.node_count)
    ]


def export():
    scaler, logistic = [step for _, step in model("stockout_model").steps]
    vec, clf = [step for _, step in model("sentiment_model").steps]
    return dict(
        dashboard=_dashboard(),
        forest=[tree(t) for t in model("demand_model").estimators_],
        knowledge=ready()["knowledge"],
        z=[NormalDist().inv_cdf(i / 100) for i in range(50, 100)],
        risk=dict(
            mean=scaler.mean_.tolist(),
            scale=scaler.scale_.tolist(),
            weights=logistic.coef_[0].tolist(),
            bias=float(logistic.intercept_[0]),
        ),
        review=dict(
            vocab={k: int(v) for k, v in vec.vocabulary_.items()},
            idf=vec.idf_.tolist(),
            weights=clf.coef_.tolist(),
            bias=clf.intercept_.tolist(),
            classes=clf.classes_.tolist(),
        ),
    )


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
    out = root / "assets"
    out.mkdir(exist_ok=True, parents=True)
    for f in Path("assets").iterdir():
        if f.name not in ["index.html", "dashboard.js", "workbench.js", "example.csv"]:
            shutil.copy(f, out / f.name)
    html = (
        Path("assets/index.html")
        .read_text(encoding="utf-8")
        .replace(
            '<a href="/docs">API reference</a>',
            "<small>Browser edition · Fitted models and keyword search</small>",
        )
        .replace("Simulated data", "Browser · Simulation")
        .replace(
            '<script src="/assets/dashboard.js">',
            '<script src="/assets/data.js"></script><script src="/assets/dashboard.js">',
        )
        .replace('"/assets/', '"assets/')
    )
    (root / "index.html").write_text(html, encoding="utf-8")
    work = (
        Path("assets/workbench.js")
        .read_text(encoding="utf-8")
        .replace(",'Import sales'", "")
        .replace('<option value="documents">Indexed documents</option>', "")
        .replace("Search local excerpts", "Search by keyword in the simulation")
        .replace(
            "They never place orders.",
            "CSV imports, embeddings and private documents require the Python edition.",
        )
    )
    (out / "workbench.js").write_text(work, encoding="utf-8")
    js = Path("assets/dashboard.js").read_text(encoding="utf-8")
    js = (
        js[: js.index("async function api(")]
        + "const api=browserService(stockData)\n"
        + js[js.index("const number=") :]
    )
    (out / "dashboard.js").write_text(
        js.replace('"/assets/', '"assets/'), encoding="utf-8"
    )
    (out / "data.js").write_text(
        Path("browser.js").read_text(encoding="utf-8")
        + "\nconst stockData="
        + json.dumps(export(), separators=(",", ":"), allow_nan=False)
        + ";\n",
        encoding="utf-8",
    )
    style = out / "workbench.css"
    style.write_text(
        style.read_text(encoding="utf-8").replace("/assets/inter.woff2", "inter.woff2")
    )
