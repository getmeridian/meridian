"""The command catalog is read from the Typer tree; core keeps only what Typer cannot know."""

from __future__ import annotations

from meridian.cli_catalog import command_argv, command_contracts, long_options, public_commands
from meridian.core.command_catalog import COMMAND_OUTPUTS


def test_every_public_command_has_an_output_mapping() -> None:
    assert sorted(set(public_commands()) - set(COMMAND_OUTPUTS)) == []


def test_every_output_mapping_names_a_public_command() -> None:
    assert sorted(set(COMMAND_OUTPUTS) - set(public_commands())) == []


def test_json_contracts_are_exactly_the_commands_that_declare_json() -> None:
    for path, command in public_commands().items():
        assert ("--json" in long_options(command)) == (COMMAND_OUTPUTS[path] is not None), path


def test_contracts_take_argv_flags_and_help_from_the_command() -> None:
    commands = public_commands()
    contracts = {contract.command: contract for contract in command_contracts()}

    route_add = contracts["route.add"]
    assert route_add.argv == ["route", "add", "EXIT", "[VALUE...]"]
    assert route_add.machine_flags == ["--via", "--preset", "--name", "--yes", "--json", "--context"]
    assert route_add.description == "Send matching destinations through WARP, directly, or nowhere"
    assert command_argv("check", commands["check"]) == ["check", "[SERVER]"]
    assert command_argv("client.remove", commands["client.remove"]) == ["client", "remove", "[NAME...]"]
    assert command_argv("relay.remove", commands["relay.remove"]) == ["relay", "remove", "RELAY"]
    assert command_argv("node.restart", commands["node.restart"]) == ["node", "restart", "NODE"]
    assert command_argv("server.billing", commands["server.billing"]) == ["server", "billing", "SERVER"]
    assert command_argv("client.routing", commands["client.routing"]) == ["client", "routing", "NAME", "[POLICY]"]
    assert "dev.preview" not in contracts


def test_command_contracts_hide_unlisted_hidden_options_and_keep_allowlisted_machine_flags() -> None:
    contracts = {contract.command: contract for contract in command_contracts()}
    deploy_flags = set(contracts["deploy"].machine_flags)
    assert "--cancel-file" in deploy_flags
    assert "--client-ips" not in deploy_flags
    assert "--no-client-ips" not in deploy_flags
    assert "--yes" in set(contracts["client.add"].machine_flags)
    # Unlisted hidden options are excluded by default.
    assert "--cancel-file" not in long_options(public_commands()["deploy"])
    assert "--cancel-file" in long_options(public_commands()["deploy"], include_hidden=True)


def test_every_finalized_json_command_is_marked_stable() -> None:
    contracts = command_contracts()
    assert contracts
    assert all(contract.stability == "stable" for contract in contracts)


def test_json_commands_do_not_use_raw_numeric_click_param_types() -> None:
    """Numeric options on --json commands parse strings inside error_context() to keep the JSON envelope."""
    for path, command in public_commands().items():
        if COMMAND_OUTPUTS[path] is None:
            continue
        for param in command.params:
            descriptor = getattr(param, "type_descriptor", None)
            annotation = getattr(descriptor, "annotation", None)
            assert annotation not in (int, float), f"{path} {param.name} uses raw numeric CLI type {annotation}"


def test_short_flags_for_node_and_relay_add() -> None:
    commands = public_commands()
    node_opts = {opt for param in commands["node.add"].params for opt in getattr(param, "opts", ())}
    relay_opts = {opt for param in commands["relay.add"].params for opt in getattr(param, "opts", ())}
    assert {"-d", "--domain", "-s", "--sni"} <= node_opts
    assert {"-s", "--sni"} <= relay_opts


def test_leaf_context_option_tracks_typer_descriptor_and_flags() -> None:
    commands = public_commands()
    context_opt = next(param for param in commands["client.list"].params if "--context" in getattr(param, "opts", ()))

    assert context_opt.metavar == "NAME"
    assert context_opt.default == ""
    assert context_opt.expose_value is False
    assert context_opt.show_default is False
