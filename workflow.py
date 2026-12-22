"""One bounded read-only workflow. No arbitrary tool selection or generated numbers."""

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from documents import index
import ledger
from grounded import compose, select_tool
from retail import compare_stores
from retrieval import catalog, rank


class State(TypedDict, total=False):
    stores: list[int]
    synthesis: dict
    question: str
    store: int | None
    stock: int
    promo: bool
    mode: str
    route: str
    hits: list
    result: dict
    reason: str
    trace: list
    answer: str
    supported: bool


def build(get_bundle, forecast, policy):
    def route(s):
        q = s["question"].lower()
        requested = {int(i) for i in re.findall(r"\bstore\s*#?\s*(\d+)\b", q)}
        if s["store"] is not None:
            requested.add(s["store"])
        store = next(iter(requested), None)
        tool = "retrieve"
        if s["mode"] == "ledger":
            if not re.search(
                "turnover|low.stock|inventory|unmet|sales|stockout|summary|units|fill rate",
                q,
            ):
                return dict(
                    route="clarify",
                    reason="Ask about turnover, low stock, sales or fill rate.",
                    trace=["validate", "clarify"],
                )
            return dict(route="ledger", trace=["validate", "ledger"])
        if s["mode"] == "sales":
            if re.search(
                r"\b(reorder|replenish|safety stock|days (?:of )?cover|order quantity)\b",
                q,
            ):
                tool = "inventory"
            elif re.search(r"\b(tomorrow|next day|day 180)\b", q) and re.search(
                r"demand|risk|stockout|forecast|predict|units", q
            ):
                tool = "forecast"
        if s["mode"] == "sales" and not re.search(
            r"profit|cost|price|revenue|supplier|salary", q
        ):
            pair = re.search(
                r"\bstores?\s*#?\s*(\d+)\s*(?:vs\.?|and|with|versus|to)\s*(?:store\s*)?#?\s*(\d+)",
                q,
            )
            if pair and re.search("compare|versus|vs|difference", q):
                ids = [int(n) for n in pair.groups()]
                if (
                    len(set(ids)) == 2
                    and all(1 <= i <= 12 for i in ids)
                    and requested.issubset(ids)
                ):
                    return dict(
                        route="compare", stores=ids, trace=["validate", "compare"]
                    )
                return dict(
                    route="clarify",
                    reason="Choose two different valid stores.",
                    trace=["validate", "clarify"],
                )
            if (
                len(requested) == 1
                and store is not None
                and 1 <= store <= 12
                and re.search("growth|stockout frequency|fill rate|demand trend", q)
            ):
                return dict(
                    route="compare", stores=[store], trace=["validate", "compare"]
                )
        reason = ""
        if len(requested) > 1 or store is not None and not 1 <= store <= 12:
            reason = (
                "Choose one store from 1 to 12 and use the same store in your question."
            )
        elif tool != "retrieve" and store is None:
            reason = "Choose a store for this calculation."
        elif s["mode"] == "sales" and re.search(
            r"\b(profits?|salary|weather|prices?|ceo|revenue|next month|costs?|returns?|suppliers?)\b",
            q,
        ):
            reason = "The simulation does not contain evidence for that request."
        if not reason and s["mode"] == "sales" and store is not None:
            choice = select_tool(s["question"])
            if choice:
                if choice == "compare":
                    return dict(
                        route="compare",
                        stores=[store],
                        trace=["validate", "local tool selector", "compare"],
                    )
                return dict(
                    store=store,
                    route=choice,
                    reason="",
                    trace=["validate", "local tool selector", choice],
                )
        if reason:
            tool = "clarify"
        return dict(store=store, route=tool, reason=reason, trace=["validate", tool])

    def search(s):
        if s["mode"] == "documents":
            rows = index(s["store"], question=s["question"])
        else:
            rows = catalog(tuple(get_bundle()["knowledge"]))
            if s["store"] is not None:
                rows = [r for r in rows if r["store"] == s["store"]]
        return dict(hits=rank(s["question"], rows, "reranked"))

    def compute(s):
        if s["route"] == "ledger":
            rows = ledger.process()["products"]
            if not rows:
                return dict(
                    reason="No saved movements. Preview and save a batch first."
                )
            return dict(
                result=dict(
                    pairs=len(rows),
                    sales_INR=round(sum(x["sales_INR"] for x in rows), 2),
                    lost_units=sum(x["lost_units"] for x in rows),
                    low=sum(x["low_stock"] for x in rows),
                ),
                hits=rows,
            )

        if s["route"] == "compare":
            rows = compare_stores(get_bundle()["data/processed_sales.csv"], s["stores"])
            return dict(
                result={
                    f"store_{r['store']}_{k}": v
                    for r in rows
                    for k, v in r.items()
                    if k != "store"
                }
            )
        args = {"store": s["store"], "stock": s["stock"]}
        if s["route"] == "forecast":
            result = forecast(**args, promotion=s["promo"])
        else:
            result = policy(**args)
        return dict(result=result)

    def verify(s):
        out = dict(trace=s["trace"] + ["verify"], supported=False)
        if s.get("reason"):
            return dict(**out, answer=s["reason"])
        if s["route"] == "ledger":
            rows = s["hits"]
            text = "Saved history by store and product. " + " ".join(
                f"{r['store']} / {r['sku']} through {r['through']} · turnover {r['turnover'] if r['turnover'] is not None else 'unavailable'}, sales INR {r['sales_INR']}, fill {r['fill_pct'] if r['fill_pct'] is not None else 'unavailable'}%, lost {r['lost_units']}, closing {r['closing']}"
                + (" (low)." if r["low_stock"] else ".")
                for r in sorted(rows, key=lambda x: not x["low_stock"])[:10]
            )
            out.update(
                answer=text,
                supported=True,
                hits=[
                    {
                        "source": "/api/movements",
                        "text": "Up to 10 rows, low stock first. Check the ledger for the complete history.",
                    }
                ],
            )
            return out
        if s["route"] == "retrieve":
            hits = s["hits"]
            if (
                not hits
                or hits[0]["cosine"] < 0.32
                or (hits[0]["bm25"] == 0 and hits[0]["cosine"] < 0.49)
            ):
                return dict(
                    **out,
                    answer="Insufficient evidence. Try a specific store, metric or document topic.",
                    hits=[],
                )
            out["hits"] = [r for r in hits if r["cosine"] >= 0.32]
            synthesis = compose(
                s["question"], out["hits"][:1] if s["mode"] == "sales" else out["hits"]
            )
            out["synthesis"] = synthesis
            out["trace"] = s["trace"] + ["rerank", synthesis["mode"], "verify"]
            answer = synthesis["answer"]
            if not synthesis["citations"]:
                return dict(**out, answer=answer)
        else:
            r = s["result"]
            if s["route"] == "compare":
                answer = "Last 30 days against the preceding 30. " + " ".join(
                    f"Store {i} had {r[f'store_{i}_demand']} units requested, {r[f'store_{i}_shortage']} unmet, demand growth {r[f'store_{i}_growth_pct']}%, stockouts on {r[f'store_{i}_stockout_pct']}% of days and {r[f'store_{i}_fill_pct']}% fill."
                    for i in s["stores"]
                )
                source = "compare"
            elif s["route"] == "forecast":
                answer = f"Store {s['store']} · Day {r['day']} demand {r['forecast']} units. Stockout probability {r['risk']:.2%} with {s['stock']} on hand. Promotion {'on' if s['promo'] else 'off'}."
                source = "forecast"
            else:
                answer = f"Store {s['store']} · Suggested order {r['order_quantity']} units. Reorder point {r['reorder_point']}. Target {r['target']} with 2 lead days, 1 review day and 95% service."
                source = "inventory"
            out["hits"] = [
                dict(
                    source="/api/" + source,
                    text="Simulation · processed_sales.csv · store "
                    + str(s.get("stores") or s["store"])
                    + " · days 0–179",
                )
            ]
        out["supported"] = True
        return dict(**out, answer=answer)

    graph = StateGraph(State)
    for name, fn in [
        ("route", route),
        ("retrieve", search),
        ("calculate", compute),
        ("verify", verify),
    ]:
        graph.add_node(name, fn)
    graph.add_edge(START, "route")
    graph.add_conditional_edges(
        "route",
        lambda s: s["route"],
        {
            "retrieve": "retrieve",
            "forecast": "calculate",
            "compare": "calculate",
            "ledger": "calculate",
            "inventory": "calculate",
            "clarify": "verify",
        },
    )
    for n in ("retrieve", "calculate"):
        graph.add_edge(n, "verify")
    graph.add_edge("verify", END)
    return graph.compile()
