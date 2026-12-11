from datetime import date, timedelta
from typing import Optional

from aws_cdk import Annotations
from constructs import IConstruct

from cdk_auto_platform.models.limits.serverless_envelope import Envelope, LimitFigure, evaluate_envelope
from cdk_auto_platform.models.limits.serverless_limits import STALE_AFTER_DAYS, stale_constants
from cdk_auto_platform.models.limits.serverless_workload import ServerlessWorkload
from cdk_auto_platform.packages.serverless_limits.report import DOC, _read_label

REFRESH_TASK = "serverless limits refresh task"
REFRESH_DUE = date(2027, 5, 25)
CARRIED = "carried over, not re-read"


def _usd(value: float) -> str:
    return f"${value:,.0f}" if value >= 100 else f"${value:,.2f}"


def _num(value: float) -> str:
    return f"{value:,.0f}" if abs(value - round(value)) < 1e-9 else f"{value:,.2f}"


def _mb(value: float) -> str:
    return f"{value:g}"


def _figure_text(f: LimitFigure) -> str:
    extra = f", {CARRIED}" if f.carried else ""
    return f"{f.label} {_num(f.declared)} of {_num(f.limit)} {f.unit} ({f.percent:.1f}%, {f.verdict}{extra})"


def _workload_text(e: Envelope) -> str:
    w = e.workload
    cache = ""
    if w.authorizer is not None:
        a = w.authorizer
        cache = f"; authorizer {_num(a.duration_ms)} ms at {_mb(a.memory_mb)} MB with " + (
            "no cache" if a.cache_ttl_seconds == 0 else f"a {_num(a.cache_ttl_seconds)} s cache missed by {_num(a.miss_share * 100)}% of requests"
        )
    return (
        f"Workload (declared): {w.users:,} users, {w.requests_per_user_per_month} requests per user per month, "
        f"peak {_num(w.peak_requests_per_second)} and burst {_num(w.burst_requests_per_second)} requests per second; "
        f"command {_num(w.command.duration_ms)} ms at {_mb(w.command.memory_mb)} MB{cache}; mechanism {w.mechanism.value}. "
        f"Every request is assumed to run this one profile: a heavy endpoint declares a second workload."
    )


def _cost_text(e: Envelope) -> str:
    w = e.workload
    parts = [f"Request path: {_usd(e.request_path_per_million)} per million requests, {_usd(sum(c.usd_per_month for c in e.cost_lines if c.name in ('api_gateway', 'command_function', 'authorizer_function', 'dynamodb')))} per month at {w.requests_per_month:,} requests."]
    for line in e.cost_lines:
        if line.name == "cognito_identity":
            parts.append(f"Identity: Cognito {'Essentials' if w.mechanism.tier == 'essentials' else 'Plus'}: {_usd(line.usd_per_month)} per month at {w.users:,} monthly active users.")
    fixed = ", ".join(f"{f.name} {_usd(f.usd_per_month)}" for f in w.fixed_monthly_lines)
    parts.append(f"Fixed monthly lines: {fixed}." if fixed else "Fixed monthly lines: none declared.")
    parts.append(f"Total: {_usd(e.monthly_total)} per month.")
    return " ".join(parts)


def _binding_text(e: Envelope) -> str:
    b = e.binding
    if e.binding_requests_per_second is None:
        return f"Binding limit: {b.label} at {b.percent:.1f}%: it depends on the profile, not on the number of users."
    return (
        f"Binding limit: {b.label} at {b.percent:.1f}%, about {e.binding_requests_per_second:,.0f} requests per second and about "
        f"{e.binding_users:,.0f} users at the same profile (linear: it assumes the same profile at higher volume)."
    )


def _raised_text(e: Envelope) -> str:
    raised = e.workload.raised_limits
    if not raised:
        return ""
    return " Raised limits: " + "; ".join(f"{r.limit} raised to {r.value:,} because {r.reason}" for r in raised) + "."


def build_envelope_report(e: Envelope) -> str:
    return (
        f"Serverless envelope, {_read_label()}. Assumptions are not measurements. "
        f"{_workload_text(e)} {_cost_text(e)} "
        f"Limits: {'; '.join(_figure_text(f) for f in e.figures)}. "
        f"{_binding_text(e)} {e.concurrency_note}{_raised_text(e)} Method and refresh: {DOC}."
    )


def _refusal(over) -> str:
    detail = "; ".join(
        f"{f.label} is above its limit: declared {_num(f.declared)} against {_num(f.limit)} {f.unit} ({f.percent:.1f}%)" for f in over
    )
    return (
        f"Serverless envelope refused: {detail}. Lower the declared workload, or declare the limit in raised_limits with the new "
        f"value and the reason (only a limit the source lets you raise); see {DOC}."
    )


def report_serverless_envelope(scope: IConstruct, workload: ServerlessWorkload, today: Optional[date] = None) -> None:
    """Print the envelope of a declared workload at synth. The template does not change.

    Above a limit that `raised_limits` does not name it raises before touching the scope. Otherwise it adds one information
    annotation, one warning per limit at 80 percent or more of its value, and one warning per stale constant.
    """
    envelope = evaluate_envelope(workload)
    if envelope.over:
        raise ValueError(_refusal(envelope.over))
    today = today or date.today()
    annotations = Annotations.of(scope)
    annotations.add_info(build_envelope_report(envelope))
    for f in envelope.warnings:
        annotations.add_warning(
            f"Serverless envelope: {f.label} is at {f.percent:.1f}% of its limit: declared {_num(f.declared)} against "
            f"{_num(f.limit)} {f.unit}. Keep the declared workload under the limit or raise the limit and declare it in raised_limits."
        )
    for c in stale_constants(today):
        age = (today - c.read_on).days
        first = (c.read_on + timedelta(days=STALE_AFTER_DAYS + 1)).isoformat()
        annotations.add_warning(
            f"Stale serverless constant {c.name}: read {c.read_on.isoformat()} ({age} days ago, the limit is {STALE_AFTER_DAYS}, "
            f"first warning {first}); re-read {c.source_url} and update models/limits/serverless_limits.py. "
            f"Follow the {REFRESH_TASK} in {DOC} (due {REFRESH_DUE.isoformat()})."
        )
