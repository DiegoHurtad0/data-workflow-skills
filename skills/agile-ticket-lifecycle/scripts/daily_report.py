"""Render a local daily from recorded evidence; commit per-source checkpoints.

Requires an explicit successful-fetch watermark per source. It does not fetch
trackers, invent progress, send a message, or schedule future runs.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from local_io import atomic_json, atomic_text, locked, nonempty, read_json, timestamp
from ticket_contract import evidence_role
from ticket_store import validate

EVIDENCE_CUTOFF_POLICY = 1
EVIDENCE_REPORT_POLICY = 3


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def cell(value) -> str:
    return str(value or "—").replace("|", "\\|").replace("\n", " ")


def supports_progress(item):
    # Preserve the old daily's unscoped progress entries without assigning
    # inspection to them. Scoped evidence must explicitly record inspection.
    legacy = "verification" not in item and "contract_version" not in item
    return (evidence_role(item) in ("artifact", "legacy")
            and (legacy or item.get("verification") == "inspected") and item["level"] != "proposal"
            and item.get("applicable", True) and item.get("retrievable", True))


def render(manifest: dict, states: list, checkpoint: dict) -> tuple[str, dict, dict]:
    if manifest.get("schema_version") != 1 or checkpoint.get("schema_version") != 1:
        raise ValueError("Unsupported manifest or checkpoint schema")
    as_of = timestamp(manifest["as_of"])
    zone = ZoneInfo(manifest.get("timezone", "America/Mexico_City"))
    cutoffs = {}
    next_checkpoint = deepcopy(checkpoint)
    cursors = next_checkpoint.setdefault("sources", {})
    seen_events = set(checkpoint.get("seen_event_keys", []))
    seen_results = set(checkpoint.get("seen_result_keys", []))
    lines = ["# Daily — " + as_of.astimezone(zone).strftime("%Y-%m-%d %H:%M %Z"), "",
             "## Cobertura", ""]
    for source in manifest["sources"]:
        nonempty(source.get("id"), "source.id")
        if source["id"] in cutoffs:
            raise ValueError("Repeated source ID")
        if type(source.get("success")) is not bool:
            raise ValueError("source.success must be a boolean")
        cutoffs[source["id"]] = None
        previous = cursors.get(source["id"], {}).get("through")
        if source["success"]:
            through = timestamp(source["through"])
            if through > as_of:
                raise ValueError("Source watermark is later than report as_of")
            if previous and through < timestamp(previous):
                raise ValueError("Source watermark would move backwards")
            cutoffs[source["id"]] = through
            cursors[source["id"]] = {"through": source["through"]}
            lines.append(f"- {source['id']}: desde {previous or 'el primer registro disponible'} hasta {source['through']}.")
        else:
            lines.append(f"- {source['id']}: actualización incompleta; se conserva el corte {previous or 'sin establecer'}. "
                         + str(source.get("reason") or "Causa no registrada."))
    lines += ["", "Los cortes avanzan únicamente tras guardar este reporte. Las fechas de los hechos se conservan; un hecho antiguo puede haberse conocido hoy.",
              "", "## Cambios por ticket", "",
              "| Ticket | Evidencia nueva | Qué significa | Siguiente acción | Bloqueo |",
              "|---|---|---|---|---|"]
    speeches = []
    evidence_lines = []
    changed = 0
    seen_tickets = set()
    for state in states:
        validate(state)
        identity = state["identity"]
        stable = [identity[k] for k in ("system", "workspace", "issue_id")]
        identity_key = digest(stable)
        if identity_key in seen_tickets:
            raise ValueError("Same stable ticket appears twice; reconcile aliases before rendering")
        seen_tickets.add(identity_key)
        ticket = identity["key"]
        chosen = []
        historical = []
        unverified = []
        missing_sources = set()
        events = sorted(state["events"], key=lambda event: (timestamp(event["observed_at"]), event["id"]))
        evidence_map = {e["id"]: e for e in state["evidence"]}
        observed = {key: timestamp(e.get("extracted_at", e["observed_at"])) for key, e in evidence_map.items()}
        replaced_at = {}
        for item in evidence_map.values():
            prior = item.get("supersedes")
            when = observed[item["id"]]
            if prior and (prior not in replaced_at or when < replaced_at[prior]):
                replaced_at[prior] = when
        for event in events:
            if event["source_id"] not in cutoffs:
                missing_sources.add(event["source_id"])
                continue
            cutoff = cutoffs[event["source_id"]]
            if cutoff is None or timestamp(event.get("extracted_at", event["observed_at"])) > cutoff:
                continue
            if event["kind"] == "scheduled":
                continue
            if timestamp(event["occurred_at"]) > cutoff:
                raise ValueError("Future event cannot be described as completed work")
            event_key = digest([stable, event["source_id"], event["source_event_id"]])
            if event_key in seen_events:
                continue
            ids = event.get("evidence_ids", [])
            # A source cutoff never exceeds as_of. Defer the whole claim without
            # consuming either key until every cited observation is available.
            if any(observed[key] > cutoff for key in ids):
                continue
            seen_events.add(event_key)
            superseded = any(key in replaced_at and replaced_at[key] <= cutoff for key in ids)
            # Inspection of a tracker notice can establish a past event only.
            # Preserve it in the trace without consuming a delivery result key.
            if (ids and not superseded and ("verification" not in event or event["verification"] == "inspected")
                    and all(evidence_role(evidence_map[key]) == "historical_event"
                            and evidence_map[key].get("applicable", True)
                            and evidence_map[key].get("retrievable", True) for key in ids)):
                historical.append(event)
                continue
            # A report can have a valid source ID. It must leave the shared
            # result key available for the subsequent inspection (F05).
            supported = (event["kind"] == "progress" and bool(ids) and not superseded
                         and ("verification" not in event or event["verification"] == "inspected")
                         and all(supports_progress(evidence_map[key]) for key in ids))
            result_key = digest([stable, event["result_key"]]) if event.get("result_key") and supported else None
            if result_key and result_key in seen_results:
                continue
            if result_key:
                seen_results.add(result_key)
            if supported:
                chosen.append(event)
            else:
                note = deepcopy(event)
                if superseded:
                    note["summary"] = "Antecedente sustituido: " + event["summary"]
                unverified.append(note)
        summaries = "; ".join(event["summary"] for event in chosen)
        meanings = "; ".join(event.get("meaning", "") for event in chosen if event.get("meaning"))
        action = state.get("next_action", {}).get("action") or "Sin siguiente acción registrada"
        blockers = "; ".join(b if isinstance(b, str) else b.get("summary", str(b)) for b in state.get("blockers", []))
        if chosen:
            changed += 1
        summary = summaries or "Sin evidencia nueva registrada en las fuentes revisadas"
        if historical:
            summary = (summaries or "Sin nueva entrega acreditada") + f"; {len(historical)} evento(s) histórico(s)"
        if unverified:
            summary += f"; {len(unverified)} nota(s) pendiente(s) de verificación"
        if missing_sources:
            summary += "; fuentes sin revisar: " + ", ".join(sorted(missing_sources))
        lines.append("| " + " | ".join(map(cell, (ticket, summary, meanings, action, blockers))) + " |")
        if chosen:
            speech = f"En {ticket}, " + "; ".join(event["summary"].rstrip(".") for event in chosen[:2]) + "."
            if chosen[0].get("meaning"):
                speech += " Esto significa que " + chosen[0]["meaning"].rstrip(".") + "."
            speech += " Mi siguiente paso es " + action.rstrip(".") + "."
        elif historical:
            speech = (f"En {ticket} hay antecedentes documentados. El estado actual sigue sin confirmar. "
                      f"Siguiente acción registrada: {action.rstrip('.')}.")
        else:
            speech = f"En {ticket} no tengo evidencia nueva verificada para este corte. Mi siguiente paso es {action.rstrip('.')} .".replace(" .", ".")
        if blockers:
            speech += " El bloqueo registrado es: " + blockers.rstrip(".") + "."
        speeches.append(f"### {ticket}\n\n{speech}")
        for event in chosen:
            evidence_lines.append(f"- {ticket} · {event['id']}: ocurrió {event['occurred_at']}; se registró {event['observed_at']}.")
            for evidence_id in event["evidence_ids"]:
                ev = evidence_map[evidence_id]
                verification = ev.get("verification", "sin modalidad de verificación registrada")
                evidence_lines.append(f"  - {evidence_id}: {ev['source_ref']} · versión {ev['artifact_version']} "
                                      f"· nivel {ev['level']} · {verification}.")
        for event in historical:
            refs = ", ".join(evidence_map[key]["source_ref"] for key in event["evidence_ids"])
            evidence_lines.append(f"- Evento histórico {ticket} · {event['id']} · {event['occurred_at']} "
                                  f"· observado {event['observed_at']} · {event['summary']} · {refs}. "
                                  "Estado actual sin confirmar.")
        for event in unverified:
            refs = [evidence_map[key]["source_ref"] for key in event.get("evidence_ids", [])]
            label = "Nota por verificar" if refs else "Nota sin evidencia"
            evidence_lines.append(f"- {label} {ticket} · {event['id']}: {event['summary']}")
            if refs:
                evidence_lines.append("  - Fuente atribuida: " + ", ".join(refs))
    lines += ["", "## Guion breve", "", "\n\n".join(speeches), "",
              "Revisa la redacción del guion contra la evidencia. Generado no significa comunicado.", "",
              "## Trazabilidad", "", "\n".join(evidence_lines) or "Sin eventos nuevos para este corte.", ""]
    next_checkpoint["revision"] = checkpoint.get("revision", 0) + 1
    next_checkpoint["seen_event_keys"] = sorted(seen_events)
    next_checkpoint["seen_result_keys"] = sorted(seen_results)
    metadata = {"as_of": manifest["as_of"], "tickets": len(states), "tickets_with_evidence": changed,
                "evidence_cutoff_policy": EVIDENCE_CUTOFF_POLICY,
                "evidence_report_policy": EVIDENCE_REPORT_POLICY,
                "generated": True, "reviewed": False, "communicated": False}
    return "\n".join(lines), next_checkpoint, metadata


def generate(manifest_path: Path, checkpoint_path: Path, output_path: Path) -> dict:
    if checkpoint_path.resolve() == output_path.resolve():
        raise ValueError("Report and checkpoint must have different paths")
    manifest = read_json(manifest_path)
    states = []
    for name in manifest["ticket_paths"]:
        path = Path(name)
        if not path.is_absolute():
            path = manifest_path.parent / path
        if output_path.resolve() == path.resolve() or checkpoint_path.resolve() == path.resolve():
            raise ValueError("Report/checkpoint cannot replace a ticket record")
        states.append(read_json(path))
    run_id = digest({"manifest": manifest, "states": states})
    with locked(checkpoint_path.with_suffix(checkpoint_path.suffix + ".lock")):
        checkpoint = read_json(checkpoint_path) if checkpoint_path.exists() else {"schema_version": 1, "revision": 0}
        if checkpoint.get("last_run_id") == run_id:
            previous_output = Path(checkpoint["last_output"])
            if not previous_output.exists() or digest(previous_output.read_text(encoding="utf-8")) != checkpoint.get("last_output_digest"):
                raise ValueError("Prior report is missing or changed; inspect before advancing its checkpoint")
            if checkpoint["last_report"].get("evidence_cutoff_policy") != EVIDENCE_CUTOFF_POLICY:
                raise ValueError("Cached report lacks the current evidence cutoff check. Preserve it and "
                                 "replay from a separate pre-run checkpoint and new output path.")
            if checkpoint["last_report"].get("evidence_report_policy") != EVIDENCE_REPORT_POLICY:
                raise ValueError("Cached report predates report verification. Replay from a separate "
                                 "pre-run checkpoint and new output path.")
            return {"already_generated": True, "output": str(previous_output), **checkpoint["last_report"]}
        text, updated, metadata = render(manifest, states, checkpoint)
        if output_path.exists() and output_path.read_text(encoding="utf-8") != text:
            raise ValueError("Report path already contains different content; choose a new run filename")
        atomic_text(output_path, text)
        updated.update({"last_run_id": run_id, "last_output": str(output_path.resolve()),
                        "last_output_digest": digest(text), "last_report": metadata})
        atomic_json(checkpoint_path, updated)
        return {"already_generated": False, "output": str(output_path.resolve()), **metadata}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(generate(args.manifest, args.checkpoint, args.output), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
