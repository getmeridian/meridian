"""What each CLI command emits for process clients, independent of JSON Schema registration.

The CLI tree owns a command's arguments, options, and help; this module owns only
what the tree cannot know: whether a command emits a JSON envelope, with which data
schemas, outcomes, and stability. `meridian.cli_catalog` joins the two.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal

from meridian.core.models import CoreModel, ErrorCategory, OutputStatus

OutcomeCategory = ErrorCategory | Literal["none"]
INTERRUPT_EXIT_MEANING = "process interrupted; no JSON envelope is emitted"


class CommandOutcome(CoreModel):
    """Structured command outcome for process clients."""

    status: OutputStatus
    exit_code: int
    category: OutcomeCategory
    meaning: str


class CommandOutput(CoreModel):
    """The JSON envelope one command emits: data schemas, completed outcomes, stability."""

    data_schema: str
    failure_data_schema: str = "empty-data"
    outcomes: list[CommandOutcome]
    stability: Literal["stable", "preview"]


class CommandContract(CoreModel):
    """Discoverable command-to-schema contract for process API clients."""

    command: str
    argv: list[str]
    envelope_schema: str
    data_schema: str
    failure_data_schema: str
    error_schema: str
    statuses: list[OutputStatus]
    outcomes: list[CommandOutcome]
    exit_codes: dict[str, str]
    machine_flags: list[str]
    interrupt_behavior: Literal["exit_130_without_envelope"] = "exit_130_without_envelope"
    stability: Literal["stable", "preview"]
    description: str


class CommandCatalogEntry(CommandContract):
    """Command contract entry with optional embedded schemas."""

    envelope: dict[str, Any] | None = None
    data: dict[str, Any] | None = None
    failure_data: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


def _ok(meaning: str, *, exit_code: int = 0, status: OutputStatus = "ok") -> CommandOutcome:
    return CommandOutcome(status=status, exit_code=exit_code, category="none", meaning=meaning)


def _user(meaning: str = "user or configuration error", *, exit_code: int = 2) -> CommandOutcome:
    return CommandOutcome(status="failed", exit_code=exit_code, category="user", meaning=meaning)


def _system(meaning: str = "system or infrastructure failure") -> CommandOutcome:
    return CommandOutcome(status="failed", exit_code=3, category="system", meaning=meaning)


_BUG = CommandOutcome(status="failed", exit_code=1, category="bug", meaning="unexpected Meridian bug")
_FAILURES = [_user(), _system(), _BUG]
_PANEL_FAILURES = [_system("system or panel failure"), _BUG]


def _verification(subject: str) -> list[CommandOutcome]:
    return [
        _ok(f"{subject} completed and passed"),
        _ok(f"{subject} completed with negative findings", exit_code=4),
        _user(),
        _system(f"{subject} failed or was inconclusive"),
        _BUG,
    ]


def _route_mutation(success: str) -> list[CommandOutcome]:
    return [
        _ok(success),
        _user("unknown exit or route, invalid values, or confirmation missing"),
        _system("apply or local-state failure"),
        _BUG,
    ]


# Every public command, keyed by its dotted path; None means human output only.
COMMAND_OUTPUTS: dict[str, CommandOutput | None] = {
    "token.capabilities": CommandOutput(
        data_schema="token-capabilities", outcomes=[_ok("capabilities listed"), *_FAILURES], stability="stable"
    ),
    "token.list": CommandOutput(
        data_schema="token-list", outcomes=[_ok("token metadata listed"), *_FAILURES], stability="stable"
    ),
    "token.create": CommandOutput(
        data_schema="token-create-result",
        outcomes=[_ok("token issued", status="changed"), _ok("token permissions previewed"), *_FAILURES],
        stability="stable",
    ),
    "token.revoke": CommandOutput(
        data_schema="token-record", outcomes=[_ok("token revoked"), *_FAILURES], stability="stable"
    ),
    "setup": None,
    "deploy": CommandOutput(
        data_schema="deploy-command-data",
        outcomes=[
            _ok("server was deployed", status="changed"),
            _ok("deploy request was validated or planned"),
            CommandOutcome(
                status="cancelled",
                exit_code=5,
                category="cancelled",
                meaning="deploy stopped at a safe point after a cancel request; re-run resumes",
            ),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "help": None,
    "client.add": CommandOutput(
        data_schema="client-add",
        outcomes=[
            _ok("all requested clients were added"),
            _ok(
                "clients were added with incomplete page or local-state follow-up",
                exit_code=3,
            ),
            _user("invalid input or client conflict"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.show": CommandOutput(
        data_schema="client-show",
        outcomes=[
            _ok("client and available handoff were returned"),
            _ok("client was returned but page repair or its local evidence save was incomplete", exit_code=3),
            _user("client not found or input error"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.usage": CommandOutput(
        data_schema="client-usage",
        outcomes=[
            _ok("daily client usage was read"),
            _user("history is off, client not found, or invalid days"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.preview": CommandOutput(
        data_schema="subscription-preview", outcomes=[_ok("format preview read"), *_FAILURES], stability="stable"
    ),
    "fleet.response-rules.test": CommandOutput(
        data_schema="response-rule-decision",
        outcomes=[_ok("app response rule test read"), *_FAILURES],
        stability="stable",
    ),
    "client.routing": CommandOutput(
        data_schema="client-routing",
        outcomes=[
            _ok("person policy read or reviewed"),
            _ok("private policy assigned", status="changed"),
            _ok("private policy unchanged", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    **{
        f"client.bulk.{action}": CommandOutput(
            data_schema="client-bulk",
            outcomes=[_ok("review or durable receipt returned"), *_FAILURES],
            stability="stable",
        )
        for action in (
            "extend",
            "expiry",
            "quota",
            "reset-traffic",
            "enable",
            "disable",
            "tag",
            "devices",
            "renewal",
            "profiles",
            "remove",
            "undo",
            "receipt",
        )
    },
    "client.list": CommandOutput(
        data_schema="client-list", outcomes=[_ok("client list was collected"), *_FAILURES], stability="stable"
    ),
    "client.set": CommandOutput(
        data_schema="client-limits",
        outcomes=[
            _ok("client limits were changed"),
            _user("client not found, nothing to change, or an invalid size, period, or date"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.reset-traffic": CommandOutput(
        data_schema="client-limits",
        outcomes=[_ok("client traffic was reset"), _user("client not found or input error"), *_PANEL_FAILURES],
        stability="stable",
    ),
    "client.extend": CommandOutput(
        data_schema="client-limits",
        outcomes=[
            _ok("client access was extended; effective status and expiry were returned"),
            _user("client not found or invalid days"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.devices": CommandOutput(
        data_schema="client-devices",
        outcomes=[
            _ok("device counts or details were returned, with any requested removals"),
            _user("client not found, invalid device ID, or conflicting removal options"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.remove": CommandOutput(
        data_schema="client-remove",
        outcomes=[
            _ok("client was removed"),
            _ok("client was removed but their connection page could not be deleted", exit_code=3),
            _ok("client was removed but an open-session cut-off timed out", exit_code=3),
            _ok("client was removed but an open-session cut-off failed", exit_code=4),
            _user("client not found or input error"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.rotate-credentials": CommandOutput(
        data_schema="client-rotate-credentials",
        outcomes=[
            _ok("connection credentials rotated; subscription URL preserved"),
            _ok("credentials rotated but an explicit cut-off timed out", exit_code=3),
            _ok("credentials rotated but an explicit cut-off failed", exit_code=4),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "client.reissue": CommandOutput(
        data_schema="client-reissue",
        outcomes=[
            _ok("client links were reissued and the new page published"),
            _ok("links were reissued but the old page, new page, or local evidence save was incomplete", exit_code=3),
            _ok("links were reissued but an open-session cut-off timed out", exit_code=3),
            _ok("links were reissued but an open-session cut-off failed", exit_code=4),
            _user("client not found, not one of the fleet's clients, or confirmation missing"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "client.enable": CommandOutput(
        data_schema="client-status",
        outcomes=[_ok("client was enabled"), _user("client not found or input error"), *_PANEL_FAILURES],
        stability="stable",
    ),
    "client.disable": CommandOutput(
        data_schema="client-status",
        outcomes=[_ok("client was disabled"), _user("client not found or input error"), *_PANEL_FAILURES],
        stability="stable",
    ),
    "node.add": None,
    "node.list": CommandOutput(
        data_schema="node-list",
        outcomes=[
            _ok("node list and panel status were collected"),
            _ok("configured nodes were listed but live panel status was unavailable", exit_code=3),
            _user("configuration error"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "node.replace": None,
    "node.restart": CommandOutput(
        data_schema="node-restart",
        outcomes=[
            _ok("the requested node units restarted and became ready"),
            _ok("one or more restart results timed out", exit_code=3),
            _ok("one or more node units failed to restart", exit_code=4),
            _user("unknown node, conflicting scope flags, or confirmation missing"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "node.sni": None,
    "node.set": CommandOutput(
        data_schema="node-set",
        outcomes=[
            _ok("exit settings were read or previewed"),
            _ok("exit settings were updated and applied", status="changed"),
            _ok("exit settings are unchanged", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "node.telegram-proxy": None,
    "node.remove": None,
    "relay.add": None,
    "relay.list": CommandOutput(
        data_schema="relay-list",
        outcomes=[
            _ok("relay list and host status were collected"),
            _ok("relay topology was listed but panel host status was unavailable", exit_code=3),
            _user("exit filter or configuration error"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "relay.remove": None,
    "relay.sni": None,
    "route.add": CommandOutput(
        data_schema="route-mutation",
        outcomes=_route_mutation("the override was added and applied"),
        stability="stable",
    ),
    "route.list": CommandOutput(
        data_schema="route-list",
        outcomes=[_ok("overrides were listed"), _user("unknown exit or configuration error"), _BUG],
        stability="stable",
    ),
    "route.remove": CommandOutput(
        data_schema="route-mutation",
        outcomes=_route_mutation("the override was removed and applied"),
        stability="stable",
    ),
    "fleet.status": CommandOutput(
        data_schema="fleet-status",
        outcomes=[
            _ok("fleet health is healthy"),
            _ok("fleet health is degraded", exit_code=4),
            _ok("fleet health is unknown", exit_code=3),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.inventory": CommandOutput(
        data_schema="fleet-inventory",
        outcomes=[
            _ok("inventory and live status were collected"),
            _ok("configured inventory was returned but live panel status was unavailable", exit_code=3),
            _user("configuration error"),
            _system(),
            _BUG,
        ],
        stability="stable",
    ),
    "fleet.upgrade": None,
    "fleet.history": CommandOutput(
        data_schema="fleet-history",
        outcomes=[_ok("the recorded revisions were listed"), *_FAILURES],
        stability="stable",
    ),
    "fleet.events": CommandOutput(
        data_schema="fleet-events",
        outcomes=[_ok("local lifecycle events were read"), *_FAILURES],
        stability="stable",
    ),
    "fleet.usage": CommandOutput(
        data_schema="traffic-daily",
        outcomes=[
            _ok("daily fleet and node usage was read"),
            _user("history is off or invalid days"),
            *_PANEL_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.export": CommandOutput(
        data_schema="fleet-export",
        outcomes=[_ok("the fleet document was exported"), *_FAILURES],
        stability="stable",
    ),
    **{
        f"fleet.{key}": CommandOutput(
            data_schema="presentation-value",
            outcomes=[
                _ok("the setting was read or previewed"),
                _ok("the setting is unchanged", status="no_changes"),
                _ok("the reviewed setting was saved", status="changed"),
                *_FAILURES,
            ],
            stability="stable",
        )
        for key in ("title", "refresh")
    },
    "fleet.contact": CommandOutput(
        data_schema="fleet-contact",
        outcomes=[
            _ok("the current owner contact was read"),
            _ok("the contact is unchanged", status="no_changes"),
            _ok("dry run: the contact change was reviewed"),
            _ok("the reviewed contact was applied", status="changed"),
            _user("invalid contact or confirmation missing"),
            _system("review, apply, or local-state failure"),
            _BUG,
        ],
        stability="stable",
    ),
    "fleet.notice.show": CommandOutput(
        data_schema="notice-state", outcomes=[_ok("notice read"), *_FAILURES], stability="stable"
    ),
    "fleet.notice.set": CommandOutput(
        data_schema="notice-state",
        outcomes=[
            _ok("notice previewed"),
            _ok("notice saved", status="changed"),
            _ok("notice unchanged", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.language": CommandOutput(
        data_schema="language-state",
        outcomes=[
            _ok("language read"),
            _ok("language saved", status="changed"),
            _ok("language unchanged", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.notice.clear": CommandOutput(
        data_schema="notice-state",
        outcomes=[
            _ok("notice cleared", status="changed"),
            _ok("notice already absent", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    **{
        "profile." + action: CommandOutput(
            data_schema="profile-list" if action == "list" else "profile-edit",
            outcomes=[
                _ok("access profiles were read or reviewed"),
                _ok("no grants changed", status="no_changes"),
                _ok("reviewed grants were applied", status="changed"),
                *_FAILURES,
            ],
            stability="stable",
        )
        for action in ("add", "set", "remove", "list")
    },
    "fleet.routing": CommandOutput(
        data_schema="fleet-routing",
        outcomes=[
            _ok("the current policy and choices were read"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.routing.set": CommandOutput(
        data_schema="fleet-routing",
        outcomes=[
            _ok("policy reviewed"),
            _ok("policy applied", status="changed"),
            _ok("policy unchanged", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "fleet.routing.explain": CommandOutput(
        data_schema="delivery-explanation", outcomes=[_ok("destination explained"), *_FAILURES], stability="stable"
    ),
    "fleet.import": CommandOutput(
        data_schema="fleet-import",
        outcomes=[
            _ok("the file matches the fleet", status="no_changes"),
            _ok("dry run: the changes and their review were shown"),
            _ok("the changes were applied", status="changed"),
            _ok(
                "the changes were applied but a client's connection page was not updated", exit_code=3, status="changed"
            ),
            _user("invalid or unsupported file, unknown server, refused edit, or confirmation missing"),
            _system("apply, panel, or local-state failure"),
            _BUG,
        ],
        stability="stable",
    ),
    "server.add": None,
    "server.list": CommandOutput(
        data_schema="server-list",
        outcomes=[_ok("saved servers and reviewed metadata were read"), *_FAILURES],
        stability="stable",
    ),
    "server.billing": CommandOutput(
        data_schema="server-set",
        outcomes=[
            _ok("current metadata was read"),
            _ok("metadata is unchanged", status="no_changes"),
            _ok("dry run: server metadata was reviewed"),
            _ok("reviewed server metadata was applied", status="changed"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "server.remove": None,
    "context.list": CommandOutput(
        data_schema="context-list",
        outcomes=[_ok("contexts were listed from local state"), _user("context or local-state error"), _BUG],
        stability="stable",
    ),
    "context.use": None,
    "context.rename": None,
    "context.remove": None,
    "check": CommandOutput(
        data_schema="check", failure_data_schema="check-failure", outcomes=_verification("check"), stability="stable"
    ),
    "test": CommandOutput(
        data_schema="test-result",
        failure_data_schema="test-failure",
        outcomes=_verification("test"),
        stability="stable",
    ),
    "probe": CommandOutput(
        data_schema="probe-result",
        failure_data_schema="probe-failure",
        outcomes=_verification("probe"),
        stability="stable",
    ),
    "doctor": None,
    "logs": None,
    "plan": CommandOutput(
        data_schema="plan-command-data",
        failure_data_schema="plan-failure",
        outcomes=[
            _ok("desired state already matches", status="no_changes"),
            _ok("changes pending", exit_code=2, status="changed"),
            _user(exit_code=1),
            _system(),
            _BUG,
        ],
        stability="stable",
    ),
    "apply": CommandOutput(
        data_schema="apply-command-data",
        failure_data_schema="apply-failure",
        outcomes=[
            _ok("desired state already matches", status="no_changes"),
            _ok("changes were applied", status="changed"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "panel": None,
    "privacy.show": CommandOutput(
        data_schema="privacy-state",
        outcomes=[_ok("privacy settings and changes were read"), *_FAILURES],
        stability="stable",
    ),
    "privacy.set": CommandOutput(
        data_schema="privacy-update",
        outcomes=[
            _ok("privacy settings were changed", status="changed"),
            _ok("privacy settings already match", status="no_changes"),
            *_FAILURES,
        ],
        stability="stable",
    ),
    "scan": None,
    "migrate": None,
    "import-3xui": None,
    "backup.pull": None,
    "backup.recovery-key": None,
    "backup.devices": None,
    "backup.revoke": None,
    "restore": None,
    "update": None,
    "teardown": None,
    "api.schemas": CommandOutput(
        data_schema="api-schemas", outcomes=[_ok("schema catalog was listed"), *_FAILURES], stability="stable"
    ),
    "api.commands": CommandOutput(
        data_schema="api-commands", outcomes=[_ok("command contracts were listed"), *_FAILURES], stability="stable"
    ),
    "api.schema": CommandOutput(
        data_schema="api-schema",
        outcomes=[_ok("schema was found"), _user("schema name is unknown"), _system(), _BUG],
        stability="stable",
    ),
    "api.workflow": CommandOutput(
        data_schema="api-workflow",
        outcomes=[_ok("workflow contract was returned"), _user("workflow name is unknown"), _system(), _BUG],
        stability="stable",
    ),
}


def command_output(command: str) -> CommandOutput | None:
    """Return what one command emits as JSON, or None for human-only and unknown commands."""
    return COMMAND_OUTPUTS.get(command)


def envelope_schema(command: str) -> str:
    """Name of the envelope schema a JSON command emits."""
    return f"{command.replace('.', '-')}-envelope"


def command_schema_bindings() -> dict[str, str]:
    """Map JSON command names to their advertised envelope schemas."""
    return {command: envelope_schema(command) for command, output in COMMAND_OUTPUTS.items() if output is not None}


def _exit_codes(outcomes: Iterable[CommandOutcome]) -> dict[str, str]:
    meanings: dict[int, list[str]] = {}
    for outcome in outcomes:
        if outcome.meaning not in meanings.setdefault(outcome.exit_code, []):
            meanings[outcome.exit_code].append(outcome.meaning)
    meanings[130] = [INTERRUPT_EXIT_MEANING]
    return {str(code): "; ".join(meanings[code]) for code in sorted(meanings)}


def command_contract(
    command: str, output: CommandOutput, *, argv: list[str], machine_flags: list[str], description: str
) -> CommandContract:
    """Join a command's output contract with the argv, flags, and help its CLI declares."""
    statuses: list[OutputStatus] = []
    for outcome in output.outcomes:
        if outcome.status not in statuses:
            statuses.append(outcome.status)
    return CommandContract(
        command=command,
        argv=argv,
        envelope_schema=envelope_schema(command),
        data_schema=output.data_schema,
        failure_data_schema=output.failure_data_schema,
        error_schema="error",
        statuses=statuses,
        outcomes=output.outcomes,
        exit_codes=_exit_codes(output.outcomes),
        machine_flags=machine_flags,
        stability=output.stability,
        description=description,
    )
