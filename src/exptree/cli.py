"""Command line interface: python -m exptree.cli <command> <tree.yaml> [options]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import priority as P
from .tree import Tree

__all__ = ["main"]


def _cmd_show(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    print(f"project: {tree.name or '(unnamed)'}")
    print(f"root P = {tree.root_prob():.3f}")
    print()
    for nid in tree._dfs_order():
        n = tree.nodes[nid]
        depth = 0
        p = n.parent
        while p:
            depth += 1
            p = tree.nodes[p].parent
        tag = f"[{n.logic}]" if n.logic else f"cost={n.cost.weighted(tree.cost_unit):.2f}"
        if n.is_leaf and (n.feasible is not None and n.feasible < 1.0):
            tag += f" 実施不可({n.feasible:.2f}): {n.blocker or '理由未記入'}"
        print(f"{'  ' * depth}{nid:<5} P={tree.prob(nid):.2f} {tag:<10} {n.claim}")
    print()
    print(tree.mermaid())
    warnings = tree.validate()
    if warnings:
        print("\nwarnings:")
        for w in warnings:
            print(" -", w)
    return 0


def _cmd_binarize(args: argparse.Namespace) -> int:
    from . import binarize as B
    from . import yamlite
    tree = Tree.load(args.tree)
    bt = B.binarize(tree, drop_undecidable=args.drop_undecidable)
    if args.out:
        yamlite.dump(bt.to_dict(), args.out)
    if args.json:
        print(json.dumps({"ok": True, "out": args.out, "root_p": bt.root_prob(),
                          "leaves": sum(1 for n in bt.nodes.values() if n.is_leaf)}, ensure_ascii=False))
    else:
        print(B.describe(bt))
        print(f"root P {tree.root_prob():.3f} -> {bt.root_prob():.3f}")
        if args.out:
            print(f"wrote {args.out}")
        else:
            for i, r in enumerate(bt.ranking()[:args.top], 1):
                print(f"{i:>2} {r['node_id']:<16} p={r['p']:.2f} score={r['score']:.1f}  {str(r['claim'])[:44]}")
    return 0


def _cmd_brief(args: argparse.Namespace) -> int:
    from . import brief as B
    tree = Tree.load(args.tree)
    if args.json:
        print(json.dumps(B.brief_dict(tree, top=args.top), ensure_ascii=False, indent=1, default=str))
    else:
        print(B.brief(tree, top=args.top))
    return 0


def _cmd_prioritize(args: argparse.Namespace) -> int:
    paths = args.tree if isinstance(args.tree, list) else [args.tree]
    if len(paths) > 1:
        trees = {Path(p).stem.replace("tree-", "").replace(".yaml", ""): Tree.load(p) for p in paths}
        rows = P.merged_ranking(trees)
        if args.json:
            print(json.dumps([{k: r.get(k) for k in ("tree", "node_id", "p", "cost", "voi", "key", "claim")} for r in rows],
                             ensure_ascii=False, indent=1))
        else:
            print(P.format_merged(rows, top=args.top))
            if rows:
                r = rows[0]
                print()
                print(f"次の実験（統合）: [{r['tree']}] {r['node_id']} — {r.get('claim')}")
        return 0
    tree = Tree.load(paths[0])
    res = P.prioritize(tree)
    if args.json:
        print(json.dumps({
            "root_p": res["root_p"],
            "expected_cost": res["expected_cost"],
            "stop": res["stop"],
            "lean_stop": res["lean_stop"],
            "order": res["order"],
        }, ensure_ascii=False, indent=1))
    else:
        print(P.format_ranking(res, top=args.top))
        if res["next"]:
            n = res["next"]
            print()
            print(f"次の実験: {n['node_id']} — {n['claim']}")
            print(f"理由: {n['rule']} / score={n['score']:.2f} / VOI={n['voi']:.3f} nat")
    if args.report:
        out = Path(args.report)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(P.report_markdown(tree, res, title=args.title or tree.name), encoding="utf-8")
        print(f"\nreport: {out}")
    return 0


def _cmd_whatif(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    out = P.what_if(tree, args.node, args.outcome, se=args.se, sp=args.sp)
    ap = out["applied"]
    res = out["result"]
    print(f"{ap['node']}: prior {ap['prior']:.3f} -> posterior {ap['posterior']:.3f} ({ap['status']})")
    print(f"root P = {res['root_p']:.3f}")
    print()
    print(P.format_ranking(res, top=args.top))
    return 0


def _parse_obs(text: str) -> list[dict]:
    out = []
    for part in (text or "").split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
            out.append({"property": k.strip(), "value": v.strip()})
        else:
            out.append({"property": part, "value": ""})
    return out


def _cmd_update(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    obs = _parse_obs(getattr(args, "obs", "") or "")
    if not obs and not args.note:
        print("注意: 観測値（--obs）もメモ（--note）も無い更新 — 空応答なら update しない", file=sys.stderr)
    if args.outcome:
        out = tree.apply_outcome(args.node, args.outcome, se=args.se, sp=args.sp)
    elif args.lr is not None:
        lo, hi = _parse_lr_range(args.lr)
        out = tree.apply_lr(args.node, lo, lr_hi=hi)
    else:
        print("need --lr or --outcome", file=sys.stderr)
        return 2
    pruned = tree.prune()
    print(f"{out['node']}: prior {out['prior']:.3f} -> posterior {out['posterior']:.3f} ({out['status']})")
    print(f"root P = {tree.root_prob():.3f}")
    if pruned:
        print("pruned:", ", ".join(pruned))
    if args.save:
        tree.save(args.tree)
        print(f"saved: {args.tree}")
    if args.ledger:
        from . import ledger as L
        L.record_experiment(
            args.ledger,
            project=Path(args.tree).resolve().parent.name,
            hypothesis_ids=[args.node],
            design=args.outcome and f"outcome={args.outcome}" or "lr update",
            measurements=obs or None,
            verdict=out["status"],
            lr=out.get("lr", args.lr),
            note=args.note,
        )
        print(f"recorded in {args.ledger}")
        from . import history as H
        H.append_snapshot(tree, args.ledger)
        print(f"snapshot appended to {args.ledger}")
    return 0


def _cmd_advise(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    if args.lr is not None:
        if not args.node:
            print("--lr needs --node", file=sys.stderr)
            return 2
        tree.apply_lr(args.node, args.lr)
    res = P.advise(tree, node_id=args.node, repeat_cost_factor=args.repeat_cost_factor)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(P.format_advice(res))
    return 0


def _cmd_cheminfo(args: argparse.Namespace) -> int:
    from . import cheminfo as C
    rows = C.load_table(args.csv)
    excl = [c.strip() for c in (args.exclude or "").split(",") if c.strip()]
    res = C.analyze(rows, args.target, smiles_col=args.smiles, exclude=excl, n_perm=args.n_perm, seed=args.seed)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(C.format_report(res, top=args.top))
    return 0


def _cmd_logic(args: argparse.Namespace) -> int:
    from . import logic as LG
    tree = Tree.load(args.tree)
    if args.split and args.split > 0:
        LG.render_split_html(tree, max_depth=args.split, out=args.out, title=args.title or tree.name)
    else:
        LG.render_html(tree, out=args.out, title=args.title or tree.name)
    print(f"wrote {args.out}")
    return 0


def _cmd_dtree(args: argparse.Namespace) -> int:
    from . import dtree as DT
    tree = Tree.load(args.tree)
    d = DT.build(tree)
    if args.out:
        if getattr(args, "split", 1) and args.split > 0:
            DT.render_split_html(d, max_depth=args.split, out=args.out, title=args.title or tree.name)
        else:
            DT.render_html(d, out=args.out, title=args.title or tree.name)
        print(f"wrote {args.out}")
    if args.text or not args.out:
        print(DT.render_text(d))
    return 0


def _cmd_board(args: argparse.Namespace) -> int:
    from . import board as BD
    tree = Tree.load(args.tree)
    html = BD.render_board_html(tree, out=args.out, title=args.title or tree.name)
    print(f"wrote {args.out} ({len(html)} bytes)")
    return 0


def _cmd_viz(args: argparse.Namespace) -> int:
    from . import viz
    tree = Tree.load(args.tree)
    viz.render_html(tree, title=args.title or tree.name, out=args.out, direction=args.direction)
    print(f"wrote {args.out}")
    return 0


def _cmd_coverage(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    cov = tree.coverage()
    if args.json:
        print(json.dumps(cov, ensure_ascii=False, indent=1))
        return 0
    print(f"leaves={cov['n_leaves']}  outside={cov['has_outside']}  P(outside)={cov['p_outside']}")
    print(f"ORゲートでOUT未設定: {cov['or_gates_without_outside'] or 'なし'}")
    print(f"魚骨カテゴリ使用: {cov['fishbone_used'] or 'なし'}")
    print(f"魚骨カテゴリ未カバー: {cov['missing_categories'] or 'なし'}")
    return 0


def _cmd_blob(args: argparse.Namespace) -> int:
    from . import blob as B
    if args.blob_cmd == "put":
        print(json.dumps(B.put(args.file, args.root), ensure_ascii=False, indent=1))
    else:
        print(str(B.path_for(args.uri, args.root)))
    return 0


def _cmd_record(args: argparse.Namespace) -> int:
    from . import blob as B
    from . import ledger as L
    files = []
    for f in (args.file or []):
        files.append(B.put(f, args.blob_root))
    rec = L.record_experiment(
        args.ledger,
        project=args.project or Path(args.ledger).resolve().parent.name,
        hypothesis_ids=[h.strip() for h in args.hyp.split(",") if h.strip()],
        design=args.design,
        conditions=L.parse_kv(args.cond),
        measurements=L.parse_measurements(args.measure),
        cost=L.parse_kv(args.cost),
        operator=args.operator,
        instrument=args.instrument,
        lot=args.lot,
        literature=[x.strip() for x in (args.lit or "").split(",") if x.strip()],
        verdict=args.verdict,
        lr=args.lr,
        note=args.note,
        files=files,
    )
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0


def _cmd_ledger(args: argparse.Namespace) -> int:
    from . import ledger as L
    print(L.summary(args.ledger))
    return 0


def _parse_lr_range(text: str) -> tuple[float, float | None]:
    t = str(text).strip()
    for sep in (":", "-", ".."):
        if sep in t:
            a, b = t.split(sep, 1)
            return float(a), float(b)
    return float(t), None


def _cmd_integrity(args: argparse.Namespace) -> int:
    from . import integrity as I

    recs = I.load_jsonl(args.path)
    res = I.check_records(recs)
    print(I.format_report(res))
    if args.write:
        I.apply_status(recs, res)
        with open(args.path, "w", encoding="utf-8") as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"wrote integrity status to {args.path}")
    return 0


def _cmd_lab(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    eq = tree.equipment
    print("ラボの設備・可能な測定:" if eq else "（tree に equipment が書かれていない）")
    for e in eq:
        print("  -", e)
    if eq:
        blocked = []
        for n in tree.iter_nodes():
            if n.is_leaf and n.needs:
                miss = [x for x in n.needs if x not in eq]
                if miss:
                    blocked.append((n.id, miss))
        if blocked:
            print("\n装置が無く実施できない葉:")
            for nid, miss in blocked:
                print(f"  - {nid}: 必要 {', '.join(miss)}")
        else:
            print("\n装置の不足で止まる葉はない")
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    from . import review as R

    tree = Tree.load(args.tree)
    res = R.review_tree(tree, round_no=(args.round or None))
    print(R.format_review(res, round_no=args.round or None))
    if args.record and args.ledger:
        R.record_review(args.ledger, res, args.round or 1)
        print(f"recorded review round {args.round or 1} in {args.ledger}")
    return 0


def _cmd_plan(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    res = tree.plan(deadline_days=args.deadline)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    dl = res["deadline_days"]
    print(f"計画: {len(res['rows'])} 件" + (f" / 期限 {dl:g} 日" if dl is not None else ""))
    for i, r in enumerate(res["rows"], 1):
        sb = f" start_by=Day{r['start_by_day']:g}" if "start_by_day" in r else ""
        print(f"  {i:>2}. {r['node']:<14} lead={r['lead_days']:g}d cum={r['cum_lead']:g}d{sb}  res={r['resource'] or '-'}")
    if res["resources_used"]:
        print("リソース使用:", ", ".join(f"{k}={v:g}/{tree.resources.get(k, '-')}" for k, v in res["resources_used"].items()))
    for k, v in res["resources_over"].items():
        print(f"  ! 予算超過: {k} {v['used']:g} > {v['capacity']:g}")
    for b in res["blocked"]:
        print(f"  待ち: {b['node']} ← {', '.join(b['waiting'])} が未解決")
    return 0


def _cmd_split(args: argparse.Namespace) -> int:
    tree = Tree.load(args.tree)
    nid = args.node
    if nid not in tree.nodes:
        print(f"no such node: {nid}", file=sys.stderr)
        return 2
    ids = [nid] + tree._descendants(nid)
    new_nodes = {}
    for i in ids:
        n = tree.nodes[i]
        if i == nid:
            n.parent = None
        new_nodes[i] = n
    new = Tree(nodes=new_nodes, root_id=nid, goal={"id": nid, "claim": tree.nodes[nid].claim},
               cost_unit=tree.cost_unit, leak=tree.leak, threshold_hi=tree.threshold_hi,
               threshold_lo=tree.threshold_lo, name=Path(args.to).resolve().parent.name)
    new.save(args.to)
    if nid in tree.nodes and tree.nodes[nid].parent:
        tree.nodes[tree.nodes[nid].parent].children = [c for c in tree.nodes[tree.nodes[nid].parent].children if c != nid]
    for i in ids:
        tree.nodes.pop(i, None)
    if args.keep_pointer:
        tree.nodes[nid] = Node(id=nid, claim=f"（{Path(args.to).name} へ移管）", kind="assumption",
                               status="supported", parent=None)
    tree.save(args.tree)
    print(f"moved {len(ids)} nodes ({nid}) -> {args.to}")
    return 0


def _cmd_exp(args: argparse.Namespace) -> int:
    from . import experiments as X

    path = Path(args.tree).with_name("experiments.jsonl")
    if args.action == "add":
        tests = [x.strip() for x in (args.tests or "").split(",") if x.strip()]
        e = X.add(path, title=args.title, cost=args.cost, lead_time_days=args.lead,
                  work_hours=args.work, tests=tests, evidence_id=args.evidence,
                  outcome=args.outcome or "", note=args.note or "")
        print(f"added {e.id}: {e.title} (tests={','.join(e.tests) or '-'})")
    elif args.action == "link":
        e = X.link(path, args.id, [x.strip() for x in (args.tests or "").split(",") if x.strip()])
        print(f"{e.id}: tests={','.join(e.tests)}")
    else:
        exps = X.load(path)
        sm = X.summary(exps)
        print(f"experiments: {sm['count']}  cost={sm['total_cost']:.2f}  lead(parallel)={sm['total_lead_days']:.1f}d  "
              f"lead(serial)={sm['serial_lead_days']:.1f}d  work={sm['total_work_hours']:.1f}h  shared={len(sm['shared'])}")
        for e in exps.values():
            print(f"  {e.id}  cost={e.cost:<5g} lead={e.lead_time_days:<5g}d work={e.work_hours:<5g}h  "
                  f"tests={','.join(e.tests) or '-'}  {e.outcome or 'planned'}  {e.title[:60]}")
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    from . import summary as S

    tree = Tree.load(args.tree)
    html_doc = S.render_summary(tree, ledger_path=args.ledger)
    out = args.out or str(Path(args.tree).with_name("reports") / "summary.html")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(html_doc, encoding="utf-8")
    print(f"wrote {out}")
    return 0


def _cmd_terms(args: argparse.Namespace) -> int:
    from . import terms as T

    print(T.render_terms(args.style))
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    from . import history as H
    from . import ledger as L

    tree = Tree.load(args.tree)
    recs = L.load(args.ledger) if args.ledger else []
    snaps = H.snapshots(recs)
    if args.timeline:
        tl = H.timeline(recs)
        if not tl:
            print("diff: スナップショットが1つ以下（履歴なし）")
            return 0
        for i, step in enumerate(tl):
            print(f"--- step {i + 1} ({step['ts']}) ---")
            print(H.format_diff(step["changes"]))
        return 0
    if not snaps:
        print("diff: スナップショットがない（update --save --ledger で記録される）")
        return 0
    last = snaps[-2] if len(snaps) >= 2 else snaps[-1]
    changes = H.diff_trees(last["tree"], tree)
    if args.json:
        print(json.dumps(changes, ensure_ascii=False, indent=1))
    else:
        print(f"--- 前回のスナップショット（{last.get('ts')}）→ 現在 ---")
        print(H.format_diff(changes, top=args.top))
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    from . import lint as L

    tree = Tree.load(args.tree)
    findings = L.lint_tree(tree)
    if args.json:
        print(json.dumps(findings, ensure_ascii=False, indent=1))
    else:
        print(L.format_lint(findings, top=args.top))
    return 0


def _cmd_cycle(args: argparse.Namespace) -> int:
    from . import cycle as CY
    from . import ledger as L

    tree = Tree.load(args.tree)
    recs = L.load(args.ledger) if args.ledger else []
    doc = CY.build_cycle_html(tree, recs, title=args.title)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(doc, encoding="utf-8")
        print(f"wrote {args.out}")
    if args.dsn:
        from . import store as S
        st = S.open_store(args.backend, args.dsn)
        try:
            st.init()
            rid = st.save_report(project=args.project or Path(args.tree).resolve().parent.name,
                                 title=args.title or tree.name or "cycle report",
                                 tree_path=args.tree, html=doc,
                                 meta={"kind": "cycle", "root_p": tree.root_prob()})
            print(f"saved report {rid} into {args.backend}")
        finally:
            st.close()
    print(CY.cycle_summary(tree, recs))
    return 0


def _cmd_fishbone(args: argparse.Namespace) -> int:
    from . import fishbone as F
    tree = Tree.load(args.tree)
    F.render_fishbone_html(tree, title=args.title, out=args.out)
    print(f"wrote {args.out}" if args.out else "ok")
    return 0


def _cmd_template(args: argparse.Namespace) -> int:
    from . import fishbone as F
    from . import yamlite
    if args.type == "fishbone":
        data = F.fishbone_template(args.effect, project=args.project or "fishbone")
    elif args.type == "fastest":
        data = F.fastest_template(args.effect, project=args.project or "fastest")
    elif args.type == "split":
        out_dir = Path(args.out).parent if args.out.endswith((".yaml", ".yml")) else Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        pair = F.split_templates(args.effect, project=args.project or "split")
        for name, data in pair.items():
            fp = out_dir / f"tree-{name}.yaml"
            yamlite.dump(data, str(fp))
            print(f"wrote {fp}")
        return 0
    elif args.type == "auto":
        case_type = (getattr(args, "case", None) or "").strip().lower()
        if case_type not in ("procedure", "mechanism"):
            print("--type auto には --case procedure|mechanism が必要（procedure=手順・移管・工程変更型, mechanism=処方・材料・物理化学型）",
                  file=sys.stderr)
            return 2
        if case_type == "procedure":
            data = F.fastest_template(args.effect, project=args.project or "fastest")
        else:
            data = F.fishbone_template(args.effect, project=args.project or "fishbone")
        print(f"case type: {case_type} -> {'fastest' if case_type == 'procedure' else 'fishbone'} template")
    else:
        print("unknown template type", file=sys.stderr)
        return 2
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    yamlite.dump(data, args.out)
    print(f"wrote {args.out}")
    return 0


def _cmd_add_node(args: argparse.Namespace) -> int:
    from . import edit as E
    tree = Tree.load(args.tree)
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    node = E.add_node(tree, parent=args.parent, id=args.id, claim=args.claim, logic=args.logic,
                      prior=args.prior, cost=args.cost, rationale=args.rationale,
                      falsification=args.falsification, tags=tags, outside=args.outside, kind=args.kind)
    print(f"added {node.id} under {args.parent}")
    if args.write:
        tree.save(args.tree)
        print(f"saved: {args.tree}")
    return 0


def _cmd_set_node(args: argparse.Namespace) -> int:
    from . import edit as E
    tree = Tree.load(args.tree)
    fields = {k: v for k, v in {
        "claim": args.claim, "prior": args.prior, "rationale": args.rationale,
        "falsification": args.falsification, "status": args.status, "tags": args.tags,
        "logic": args.logic, "cost": args.cost,
    }.items() if v is not None}
    node = E.update_node(tree, args.id, **fields)
    print(f"updated {node.id}: {', '.join(fields) or '(no fields)'}")
    if args.write:
        tree.save(args.tree)
        print(f"saved: {args.tree}")
    return 0


def _cmd_rm_node(args: argparse.Namespace) -> int:
    from . import edit as E
    tree = Tree.load(args.tree)
    removed = E.remove_node(tree, args.id)
    print(f"removed {len(removed)} node(s): {', '.join(removed)}")
    if args.write:
        tree.save(args.tree)
        print(f"saved: {args.tree}")
    return 0


def _cmd_draft(args: argparse.Namespace) -> int:
    from . import cheminfo as C
    from . import draft as D
    from . import ml as M

    rows = C.load_table(args.csv)
    excl = [c.strip() for c in (args.exclude or "").split(",") if c.strip()]
    X, names = M.featurize(rows, args.target, exclude=excl, include_transforms=False,
                           include_interactions=False, include_ratios=False)
    y = [float(r[args.target]) for r in rows]
    cands = D.candidate_leaves(X, names, y, method=args.method, top=args.top, n_boot=args.n_boot)
    if not cands:
        print("no candidates")
        return 0
    print(f"candidates ({args.method}):")
    for c in cands:
        ev = f"freq={c['freq']:.2f}" if "freq" in c else f"MI={c['score']:.3f}"
        print(f"  {c['name']:<28} {ev}  prior={c['prior']:.2f}")
    if args.tree:
        tree = Tree.load(args.tree)
        nodes = D.make_nodes(cands, args.parent, args.target)
        added = D.attach(tree, nodes, args.parent)
        print(f"attached {len(added)} leaves under {args.parent}: {', '.join(added) or '(none new)'}")
        if args.write and added:
            tree.save(args.tree)
            print(f"saved: {args.tree}")
        else:
            print("(dry run; pass --write to save)")
    return 0


def _cmd_select(args: argparse.Namespace) -> int:
    from . import cheminfo as C
    from . import ml as M
    from . import select as S

    rows = C.load_table(args.csv)
    excl = [c.strip() for c in (args.exclude or "").split(",") if c.strip()]
    X, names = M.featurize(rows, args.target, smiles_col=args.smiles,
                           include_transforms=not args.no_transforms,
                           include_interactions=args.interactions,
                           include_ratios=args.interactions, exclude=excl)
    y = [float(r[args.target]) for r in rows]
    if args.method == "mi":
        res = S.mi_screen(X, y, names)
    elif args.method == "stability":
        res = S.stability_selection(X, y, names, n_boot=args.n_boot, alpha=args.alpha)
    elif args.method == "best":
        res = S.best_subset(X, y, names, max_k=args.max_k)
    elif args.method == "lasso":
        path = S.lasso_path(X, y)
        res = [{"alpha": p["alpha"], "nnz": p["nnz"],
                "features": [names[j] for j, c in enumerate(p["coef"]) if abs(c) > 1e-9]} for p in path]
    else:  # forward
        fw = C.forward_select(X, names, y, max_features=args.max_k)
        res = [{"k": len(fw.get("features", [])), "r2": fw.get("best_r2", 0.0),
                "features": fw.get("features", [])}]
    out = {"method": args.method, "n": len(y), "p": len(names), "results": res}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    else:
        print(S.format_report(out, top=args.top))
    return 0


def _cmd_ml(args: argparse.Namespace) -> int:
    from . import cheminfo as C
    from . import ml as M

    rows = C.load_table(args.csv)
    excl = [c.strip() for c in (args.exclude or "").split(",") if c.strip()]
    X, names = M.featurize(rows, args.target, smiles_col=args.smiles,
                           include_interactions=not args.no_interactions, exclude=excl)
    y = [float(r[args.target]) for r in rows]
    if args.model == "knn":
        make = lambda: M.KNN(args.k)  # noqa: E731
    else:
        make = lambda: M.Ridge(args.alpha)  # noqa: E731
    cv = M.loocv(make, X, y)
    model = make().fit(X, y)
    imp = M.permutation_importance(model, X, y, names, n_repeats=5)
    shap = M.shapley_values(model, X, names, n_samples=args.n_samples)
    top_feat = shap["ranking"][0]["feature"]
    pdp = {"feature": top_feat, "points": M.partial_dependence(model, X, names.index(top_feat))}
    coefs = None
    if isinstance(model, M.Ridge):
        coefs = sorted(({"feature": nm, "coef": c} for nm, c in zip(names, model.coef)),
                       key=lambda d: -abs(d["coef"]))
    res = {"n": len(y), "p": len(names), "model": args.model, "loocv": cv,
           "importance": imp, "shap": shap, "pdp": pdp, "coefficients": coefs}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    else:
        print(M.format_report(res, top=args.top))
    return 0


def _cmd_bo(args: argparse.Namespace) -> int:
    from . import bo as B
    from . import cheminfo as C

    if args.bo_cmd == "init":
        names, bounds = B.parse_bounds(args.bounds)
        rows = B.initial_design(bounds, args.n, seed=args.seed)
        print("\t".join(names))
        for r in rows:
            print("\t".join(f"{v:g}" for v in r))
        return 0

    rows = C.load_table(args.csv)
    xs = [c.strip() for c in args.x.split(",") if c.strip()]
    if args.bounds:
        names, bounds = B.parse_bounds(args.bounds)
        if names != xs:
            print("bounds order must match --x", file=sys.stderr)
            return 2
    else:
        bounds = []
        for c in xs:
            vals = [float(r[c]) for r in rows if r.get(c) not in (None, "")]
            bounds.append((min(vals), max(vals)))
    X = [[float(r[c]) for c in xs] for r in rows]
    y = [float(r[args.y]) for r in rows]
    sign = -1.0 if args.minimize else 1.0
    res = B.suggest(X, [sign * v for v in y], bounds, n_candidates=args.n_candidates, seed=args.seed,
                    acq=args.acq, xi=args.xi, beta=args.beta, noise=args.noise,
                    lengthscale=args.lengthscale)
    res["pred_mean"] *= sign
    res["best_so_far"] *= sign
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"next: " + ", ".join(f"{k}={v:.4g}" for k, v in zip(xs, res["x"])))
        print(f"acq={res['acq']} value={res['acq_value']:.4g} pred_mean={res['pred_mean']:.4g} "
              f"pred_sd={res['pred_sd']:.4g} (best so far={res['best_so_far']:.4g}, ls={res['lengthscale']})")
    return 0


def _cmd_infer(args: argparse.Namespace) -> int:
    from . import bn

    tree = Tree.load(args.tree)
    ev: dict[str, bool] = {}
    for part in (args.evidence or "").split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        ev[k.strip()] = v.strip().lower() in ("true", "1", "yes", "t", "supported")
    if args.json:
        print(json.dumps(bn.infer(tree, ev), ensure_ascii=False, indent=1))
    else:
        print(bn.explain(tree, ev))
    return 0


def _cmd_doe(args: argparse.Namespace) -> int:
    from . import doe as D
    if args.factorial:
        levels: dict[str, list[str]] = {}
        for part in args.factorial.split(";"):
            k, _, v = part.partition("=")
            levels[k.strip()] = [x.strip() for x in v.split(",") if x.strip()]
        rows = D.full_factorial(levels)
        print("\t".join(levels))
        for r in rows:
            print("\t".join(str(r[k]) for k in levels))
        print(f"runs: {len(rows)}")
    elif args.effect is not None and args.sd is not None:
        print(D.format_plan(args.effect, args.sd, args.alpha, args.power))
    else:
        print("need --effect/--sd or --factorial", file=sys.stderr)
        return 2
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from . import priority as P
    from . import store as S
    from . import viz as V
    from .tree import Tree

    st = S.open_store(args.backend, args.dsn)
    try:
        st.init()
        if args.report_cmd == "save":
            t = Tree.load(args.tree)
            res = P.prioritize(t)
            title = args.title or t.name or Path(args.tree).resolve().parent.name
            doc = V.render_html(t, title=title)
            meta = {"root_p": res["root_p"], "next": (res["next"] or {}).get("node_id"),
                    "stop": res["stop"], "outside_p": t.outside_probability()}
            rid = st.save_report(project=args.project or Path(args.tree).resolve().parent.name,
                                 title=title, tree_path=args.tree, html=doc, meta=meta)
            print(f"saved report {rid} ({len(doc)} chars) into {args.backend}")
            if args.out:
                Path(args.out).write_text(doc, encoding="utf-8")
                print(f"wrote {args.out}")
        elif args.report_cmd == "list":
            for r in st.list_reports(args.project):
                print(f"{r['id']}  {r['project']}  {r['ts']}  {r['title']}")
        elif args.report_cmd == "show":
            r = st.get_report(args.id)
            if not r:
                print(f"report {args.id} not found")
                return 1
            if args.out:
                Path(args.out).write_text(r["html"], encoding="utf-8")
                print(f"wrote {args.out}")
            else:
                print(r["html"])
    finally:
        st.close()
    return 0


def _cmd_store(args: argparse.Namespace) -> int:
    from . import store as S
    st = S.open_store(args.backend, args.dsn)
    try:
        if args.store_cmd == "init":
            st.init()
            print(f"initialized {args.backend} store: {args.dsn}")
        elif args.store_cmd == "sync":
            st.init()
            n = 0
            for path in args.files:
                fp = Path(path)
                if fp.suffix != ".jsonl":
                    continue
                for line in fp.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    if "paper_id" in rec:
                        st.upsert_literature(rec)
                        n += 1
                    elif "id" in rec and "hypothesis_ids" in rec:
                        st.upsert_experiment(rec)
                        n += 1
            print(f"synced {n} records into {args.backend}")
        elif args.store_cmd == "list":
            rows = st.list_experiments(args.project)
            if not rows:
                print("(no experiments)")
            for r in rows:
                print(f"{r.get('id')}  {r.get('project')}  {r.get('ts')}  {r.get('note', '')[:60]}")
        elif args.store_cmd == "query":
            rows = st.query(args.sql)
            print(json.dumps(rows, ensure_ascii=False, indent=1))
    finally:
        st.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="exptree", description="Experiment planning assistant (Phase 1: logic tree + minimal order)")
    sub = ap.add_subparsers(dest="command", required=True)

    s = sub.add_parser("show", help="show tree structure, probabilities and mermaid")
    s.add_argument("tree")
    s.set_defaults(func=_cmd_show)

    s = sub.add_parser("binarize", help="make a binary, decidable-only tree with the top-priority branch first")
    s.add_argument("tree")
    s.add_argument("--out", default=None)
    s.add_argument("--top", type=int, default=8)
    s.add_argument("--drop-undecidable", action="store_true", help="判断不能な葉を落とす（既定は下へ寄せる）")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_binarize)

    s = sub.add_parser("brief", help="one-screen summary for humans (goal, progress, next 1 action, stop rule)")
    s.add_argument("tree")
    s.add_argument("--top", type=int, default=3)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_brief)

    s = sub.add_parser("prioritize", help="rank experiments by the minimal-order rule (one or several trees: merged by VOI/cost)")
    s.add_argument("tree", nargs="+")
    s.add_argument("--top", type=int, default=None)
    s.add_argument("--report", default=None, help="write a markdown report to this path")
    s.add_argument("--title", default=None)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_prioritize)

    s = sub.add_parser("whatif", help="apply a hypothetical outcome and re-rank (not saved)")
    s.add_argument("tree")
    s.add_argument("--node", required=True)
    s.add_argument("--outcome", required=True, choices=["true", "false"])
    s.add_argument("--se", type=float, default=1.0)
    s.add_argument("--sp", type=float, default=1.0)
    s.add_argument("--top", type=int, default=None)
    s.set_defaults(func=_cmd_whatif)

    s = sub.add_parser("update", help="apply an observed LR or outcome (optionally save)")
    s.add_argument("tree")
    s.add_argument("--node", required=True)
    s.add_argument("--lr", type=str, default=None, help="LR as a number (20) or a range (20:100)")
    s.add_argument("--outcome", default=None, choices=["true", "false"])
    s.add_argument("--se", type=float, default=1.0)
    s.add_argument("--sp", type=float, default=1.0)
    s.add_argument("--save", action="store_true")
    s.add_argument("--ledger", default=None, help="also append this result to the ledger JSONL")
    s.add_argument("--note", default="")
    s.add_argument("--obs", default="", help="観測値: \"haze=3.97; sd=0.1\" 形式（; 区切り）")
    s.set_defaults(func=_cmd_update)

    s = sub.add_parser("advise", help="recommend the next action after an inconclusive result")
    s.add_argument("tree")
    s.add_argument("--node", default=None)
    s.add_argument("--lr", type=float, default=None, help="apply this LR in memory before advising")
    s.add_argument("--repeat-cost-factor", type=float, default=2.5)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_advise)

    s = sub.add_parser("cheminfo", help="small-N feature discovery from a mixed table (+ SMILES descriptors)")
    s.add_argument("csv")
    s.add_argument("--target", required=True)
    s.add_argument("--smiles", default="smiles")
    s.add_argument("--exclude", default="", help="comma separated columns to drop (e.g. other outcomes)")
    s.add_argument("--top", type=int, default=8)
    s.add_argument("--n-perm", type=int, default=2000)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_cheminfo)

    s = sub.add_parser("logic", help="MECE logic tree view (top-down, short labels) as HTML")
    s.add_argument("tree")
    s.add_argument("--out", required=True)
    s.add_argument("--title", default=None)
    s.add_argument("--split", type=int, default=2, help="深さ N ごとにパネルへ分割（0=分割しない、既定 2）")
    s.set_defaults(func=_cmd_logic)

    s = sub.add_parser("dtree", help="decision tree: node = action (check/experiment), edge = Yes/No outcome")
    s.add_argument("tree")
    s.add_argument("--out", default=None)
    s.add_argument("--text", action="store_true")
    s.add_argument("--title", default=None)
    s.add_argument("--split", type=int, default=3, help="深さ N ごとにパネルへ分割（0=分割しない、既定 3）")
    s.set_defaults(func=_cmd_dtree)

    s = sub.add_parser("board", help="compact human board (事実確認 / 原因確認 / 対策) as HTML")
    s.add_argument("tree")
    s.add_argument("--out", required=True)
    s.add_argument("--title", default=None)
    s.set_defaults(func=_cmd_board)

    s = sub.add_parser("viz", help="render the tree to a self-contained HTML (SVG)")
    s.add_argument("tree")
    s.add_argument("--out", required=True)
    s.add_argument("--title", default=None)
    s.add_argument("--direction", default="lr", choices=["tb", "lr"], help="lr=左から右（既定・初期の見た目）/ tb=上から下")
    s.set_defaults(func=_cmd_viz)

    s = sub.add_parser("coverage", help="check hypothesis-space coverage (outside node, 6M tags)")
    s.add_argument("tree")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_coverage)

    s = sub.add_parser("record", help="append an experiment record to the ledger (GEMD-lite JSONL)")
    s.add_argument("ledger")
    s.add_argument("--project", default=None)
    s.add_argument("--hyp", required=True, help="hypothesis ids, comma separated")
    s.add_argument("--design", default="", help="design name (e.g. 3点系列)")
    s.add_argument("--cond", default="", help="conditions: 'NaCl_pct=0.5,1.0,1.5; temp_C=5'")
    s.add_argument("--measure", default="", help="measurements: 'viscosity=7200,4800,8100 mPa·s'")
    s.add_argument("--cost", default="", help="cost: 'runs=2; days=3'")
    s.add_argument("--operator", default="")
    s.add_argument("--instrument", default="")
    s.add_argument("--lot", default="")
    s.add_argument("--lit", default="", help="literature ids, comma separated")
    s.add_argument("--verdict", default=None, choices=["supported", "refuted", "inconclusive"])
    s.add_argument("--lr", type=float, default=None)
    s.add_argument("--note", default="")
    s.add_argument("--file", action="append", default=[], help="attach a file (copied to the blob store)")
    s.add_argument("--blob-root", default="data/blobs")
    s.set_defaults(func=_cmd_record)

    s = sub.add_parser("ledger", help="summarize the experiment ledger")
    s.add_argument("ledger")
    s.set_defaults(func=_cmd_ledger)

    s = sub.add_parser("blob", help="content-addressed blob store (local blob:// URIs)")
    bsub = s.add_subparsers(dest="blob_cmd", required=True)
    p2 = bsub.add_parser("put")
    p2.add_argument("file")
    p2.add_argument("--root", default="data/blobs")
    p2.set_defaults(func=_cmd_blob)
    p2 = bsub.add_parser("path")
    p2.add_argument("uri")
    p2.add_argument("--root", default="data/blobs")
    p2.set_defaults(func=_cmd_blob)

    s = sub.add_parser("integrity", help="deterministic evidence integrity checks (GRIM / duplicates / midpoint / retraction)")
    s.add_argument("path")
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_integrity)

    s = sub.add_parser("lab", help="show available equipment and leaves that cannot be run")
    s.add_argument("tree")
    s.set_defaults(func=_cmd_lab)

    s = sub.add_parser("review", help="3-pass tree review (decomposition / testability / weights)")
    s.add_argument("tree")
    s.add_argument("--round", type=int, default=0)
    s.add_argument("--record", action="store_true")
    s.add_argument("--ledger", default=None)
    s.set_defaults(func=_cmd_review)

    s = sub.add_parser("plan", help="deadline-aware + resource-aware plan along the minimal order")
    s.add_argument("tree")
    s.add_argument("--deadline", type=float, default=None, help="deadline in days from now")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_plan)

    s = sub.add_parser("split", help="move a subtree to another tree file (dev tree -> production tree)")
    s.add_argument("tree")
    s.add_argument("--node", required=True)
    s.add_argument("--to", required=True)
    s.add_argument("--keep-pointer", action="store_true")
    s.set_defaults(func=_cmd_split)

    s = sub.add_parser("exp", help="experiment layer (experiments.jsonl): add / link / list")
    s.add_argument("action", choices=["add", "link", "list"])
    s.add_argument("tree")
    s.add_argument("--id", default="")
    s.add_argument("--title", default="")
    s.add_argument("--cost", type=float, default=0.0)
    s.add_argument("--lead", type=float, default=0.0)
    s.add_argument("--work", type=float, default=0.0)
    s.add_argument("--tests", default="")
    s.add_argument("--evidence", default="")
    s.add_argument("--outcome", default="")
    s.add_argument("--note", default="")
    s.set_defaults(func=_cmd_exp)

    s = sub.add_parser("summary", help="one-page summary HTML (goal, layers, ranking, timeline, P history)")
    s.add_argument("tree")
    s.add_argument("--ledger", default=None)
    s.add_argument("--out", default=None)
    s.set_defaults(func=_cmd_summary)

    s = sub.add_parser("terms", help="vocabulary mapping for the same tree (hypothesis / fta / fmea / fishbone / qfd)")
    s.add_argument("--style", default="hypothesis", choices=["hypothesis", "fta", "fmea", "fishbone", "qfd"])
    s.set_defaults(func=_cmd_terms)

    s = sub.add_parser("diff", help="hypothesis update diff (last snapshot -> current tree, or --timeline)")
    s.add_argument("tree")
    s.add_argument("--ledger", default=None)
    s.add_argument("--timeline", action="store_true")
    s.add_argument("--top", type=int, default=60)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_diff)

    s = sub.add_parser("lint", help="hypothesis lint: are leaves written as testable claims?")
    s.add_argument("tree")
    s.add_argument("--top", type=int, default=30)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_lint)

    s = sub.add_parser("cycle", help="cycle report: 目的/仮説/実験/結果/結論/次のアクション (HTML)")
    s.add_argument("tree")
    s.add_argument("--ledger", default=None)
    s.add_argument("--out", default=None)
    s.add_argument("--title", default=None)
    s.add_argument("--project", default=None)
    s.add_argument("--backend", default="sqlite", choices=["sqlite", "duckdb", "postgres", "snowflake", "databricks"])
    s.add_argument("--dsn", default=None)
    s.set_defaults(func=_cmd_cycle)

    s = sub.add_parser("fishbone", help="render the 6M fishbone (SVG/HTML) from the tree")
    s.add_argument("tree")
    s.add_argument("--out", default=None)
    s.add_argument("--title", default=None)
    s.set_defaults(func=_cmd_fishbone)

    s = sub.add_parser("template", help="starter tree templates (fishbone / fastest / auto)")
    s.add_argument("--type", default="fishbone", choices=["fishbone", "fastest", "auto", "split"])
    s.add_argument("--case", default=None, choices=["procedure", "mechanism"],
                   help="--type auto: procedure=手順・移管・工程変更型 → fastest, mechanism=処方・材料・物理化学型 → fishbone")
    s.add_argument("--effect", required=True)
    s.add_argument("--project", default=None)
    s.add_argument("--out", required=True, help="split のときは出力ディレクトリ（tree-cause.yaml / tree-fix.yaml）")
    s.set_defaults(func=_cmd_template)

    s = sub.add_parser("add-node", help="add a node to the tree (agent-friendly edit)")
    s.add_argument("tree")
    s.add_argument("--parent", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--claim", required=True)
    s.add_argument("--kind", default="claim")
    s.add_argument("--logic", default=None, choices=["AND", "OR", "and", "or"])
    s.add_argument("--prior", type=float, default=None)
    s.add_argument("--cost", type=float, default=1.0)
    s.add_argument("--rationale", default="")
    s.add_argument("--falsification", default="")
    s.add_argument("--tags", default="")
    s.add_argument("--outside", action="store_true")
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_add_node)

    s = sub.add_parser("set-node", help="update fields of a node (agent-friendly edit)")
    s.add_argument("tree")
    s.add_argument("--id", required=True)
    s.add_argument("--claim", default=None)
    s.add_argument("--prior", type=float, default=None)
    s.add_argument("--rationale", default=None)
    s.add_argument("--falsification", default=None)
    s.add_argument("--status", default=None, choices=["open", "supported", "refuted", "inconclusive", "pruned"])
    s.add_argument("--tags", default=None)
    s.add_argument("--logic", default=None, choices=["AND", "OR", "and", "or"])
    s.add_argument("--cost", type=float, default=None)
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_set_node)

    s = sub.add_parser("rm-node", help="remove a node and its subtree (agent-friendly edit)")
    s.add_argument("tree")
    s.add_argument("--id", required=True)
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_rm_node)

    s = sub.add_parser("draft", help="data-driven hypothesis drafting: attach candidate leaves to a tree")
    s.add_argument("csv")
    s.add_argument("--target", required=True)
    s.add_argument("--tree", default=None)
    s.add_argument("--parent", default=None, help="OR gate to attach the candidate leaves under")
    s.add_argument("--method", default="stability", choices=["stability", "mi"])
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--n-boot", type=int, default=40)
    s.add_argument("--exclude", default="")
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_draft)

    s = sub.add_parser("select", help="explanatory-variable discovery (MI, LASSO, stability selection, best subset)")
    s.add_argument("csv")
    s.add_argument("--target", required=True)
    s.add_argument("--smiles", default=None)
    s.add_argument("--method", default="stability", choices=["mi", "lasso", "stability", "best", "forward"])
    s.add_argument("--alpha", type=float, default=None)
    s.add_argument("--n-boot", type=int, default=40)
    s.add_argument("--max-k", type=int, default=3)
    s.add_argument("--exclude", default="", help="columns to drop (comma separated)")
    s.add_argument("--interactions", action="store_true")
    s.add_argument("--no-transforms", action="store_true")
    s.add_argument("--top", type=int, default=10)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_select)

    s = sub.add_parser("ml", help="small-data ML + explainability (permutation importance, SHAP, PDP)")
    s.add_argument("csv")
    s.add_argument("--target", required=True)
    s.add_argument("--smiles", default=None)
    s.add_argument("--model", default="ridge", choices=["ridge", "knn"])
    s.add_argument("--alpha", type=float, default=1.0)
    s.add_argument("--k", type=int, default=3)
    s.add_argument("--no-interactions", action="store_true")
    s.add_argument("--exclude", default="", help="columns to drop (comma separated)")
    s.add_argument("--n-samples", type=int, default=60)
    s.add_argument("--top", type=int, default=8)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_ml)

    s = sub.add_parser("bo", help="Bayesian optimization (GP + EI/UCB/PI)")
    bsub = s.add_subparsers(dest="bo_cmd", required=True)
    p2 = bsub.add_parser("suggest")
    p2.add_argument("csv")
    p2.add_argument("--x", required=True, help="comma separated factor columns")
    p2.add_argument("--y", required=True, help="objective column (maximised)")
    p2.add_argument("--bounds", default=None, help='"a=0,1;b=10,20" (order must match --x)')
    p2.add_argument("--acq", default="ei", choices=["ei", "ucb", "pi"])
    p2.add_argument("--xi", type=float, default=0.01)
    p2.add_argument("--beta", type=float, default=2.0)
    p2.add_argument("--noise", type=float, default=0.01)
    p2.add_argument("--lengthscale", type=float, default=None)
    p2.add_argument("--n-candidates", type=int, default=2000)
    p2.add_argument("--seed", type=int, default=0)
    p2.add_argument("--minimize", action="store_true", help="minimise --y instead of maximising")
    p2.add_argument("--json", action="store_true")
    p2.set_defaults(func=_cmd_bo)
    p2 = bsub.add_parser("init")
    p2.add_argument("--bounds", required=True, help='"a=0,1;b=10,20"')
    p2.add_argument("--n", type=int, default=6)
    p2.add_argument("--seed", type=int, default=0)
    p2.set_defaults(func=_cmd_bo)

    s = sub.add_parser("infer", help="exact Bayesian inference with evidence (explains away)")
    s.add_argument("tree")
    s.add_argument("--evidence", default="", help='e.g. "H_pH=false,H_salt=true"')
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_infer)

    s = sub.add_parser("doe", help="DoE-lite: sample size from effect/sd, full factorial tables")
    s.add_argument("--effect", type=float, default=None)
    s.add_argument("--sd", type=float, default=None)
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    s.add_argument("--factorial", default=None, help='e.g. "NaCl=0.5,1.5; pH=7.5,8.5"')
    s.set_defaults(func=_cmd_doe)

    s = sub.add_parser("report", help="render a report (HTML) and keep it in the SQL store")
    rsub = s.add_subparsers(dest="report_cmd", required=True)
    p2 = rsub.add_parser("save")
    p2.add_argument("tree")
    p2.add_argument("--backend", default="sqlite", choices=["sqlite", "duckdb", "postgres", "snowflake", "databricks"])
    p2.add_argument("--dsn", required=True if False else True)
    p2.add_argument("--title", default=None)
    p2.add_argument("--project", default=None)
    p2.add_argument("--out", default=None)
    p2.set_defaults(func=_cmd_report)
    p2 = rsub.add_parser("list")
    p2.add_argument("--backend", default="sqlite", choices=["sqlite", "duckdb", "postgres", "snowflake", "databricks"])
    p2.add_argument("--dsn", required=True)
    p2.add_argument("--project", default=None)
    p2.set_defaults(func=_cmd_report)
    p2 = rsub.add_parser("show")
    p2.add_argument("id")
    p2.add_argument("--backend", default="sqlite", choices=["sqlite", "duckdb", "postgres", "snowflake", "databricks"])
    p2.add_argument("--dsn", required=True)
    p2.add_argument("--out", default=None)
    p2.set_defaults(func=_cmd_report)

    st = sub.add_parser("store", help="SQL store backends (sqlite/duckdb/postgres/snowflake/databricks)")
    stsub = st.add_subparsers(dest="store_cmd", required=True)
    for name in ("init", "sync", "list", "query"):
        p2 = stsub.add_parser(name)
        p2.add_argument("--backend", default="sqlite", choices=["sqlite", "duckdb", "postgres", "snowflake", "databricks"])
        p2.add_argument("--dsn", required=True)
        if name == "sync":
            p2.add_argument("files", nargs="+")
        if name == "list":
            p2.add_argument("--project", default=None)
        if name == "query":
            p2.add_argument("sql")
        p2.set_defaults(func=_cmd_store)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
