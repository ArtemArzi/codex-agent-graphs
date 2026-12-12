"""Astra trial: per-home choices, exact migration and reapplication without drift."""
import contextlib
import io
import importlib.util
import json
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("trial_sync", ROOT / "scripts/sync_desktop.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
install = sync.installer
routing = install.routing
FIXTURES = ROOT / "tests/fixtures"
ASTRA = "gpt-6.3-astra"


def old_home(home, release="sol62"):
    # Reconstruct the released Sol-era installation without using a real home.
    home.mkdir()
    (home / "agents").mkdir()
    old_text = (FIXTURES / f"routing-{release}.toml").read_text()
    old = tomllib.loads(old_text)
    (home / "model-routing.toml").write_text(old_text)
    old_template = (FIXTURES / "deep-reviewer-sol62.template.toml").read_text()
    for role, description in install.role_descriptions().items():
        if role == "deep_reviewer":
            body = ('# Generated from policies/model-routing.toml and the role template.\n'
                    f'model = "{old["roles"][role]["model"]}"\n'
                    f'model_reasoning_effort = "{old["roles"][role]["effort"]}"\n' + old_template)
        else:
            body = routing.render_agent(role, description, old)
        (home / "agents" / (role + ".toml")).write_text(body)
    (home / "AGENTS.md").write_text("# Personal\n" + routing.POLICY_START + "\n" +
                                    routing.render_policy(old) + routing.POLICY_END + "\n# End\n")
    block = install.managed_block({"deep_reviewer": {"nickname_candidates": ["Custom"]}})
    block = block.replace(install.role_descriptions()["deep_reviewer"],
                          tomllib.loads(old_template)["description"])
    text = ('model = "gpt-6.2-astra"\nmodel_reasoning_effort = "xhigh"\n'
            'service_tier = "default"\nmodel_context_window = 500000\n'
            'suppress_unstable_features_warning = true\napprovals_reviewer = "auto_review"\n'
            'project_doc_fallback_filenames = ["CLAUDE.md"]\nproject_doc_max_bytes = 65536\n'
            'personality = "pragmatic"\nmodel_verbosity = "low"\nmodel_reasoning_summary = "concise"\n'
            '[features]\nmulti_agent = true\nhooks = true\nmemories = true\nmentions_v2 = true\n'
            'prevent_idle_sleep = true\n[features.multi_agent_v2]\nenabled = true\n'
            f'usage_hint_text = {json.dumps(routing.usage_hint(old))}\n[agents]\nmax_threads = 6\n'
            f'max_depth = 1\nenabled = true\ndefault_subagent_model = "{old["auxiliary"]["model"]}"\n'
            'default_subagent_reasoning_effort = "medium"\n'
            '[mcp_servers.local]\ncommand = "example"\n\n' + block)
    (home / "config.toml").write_text(text)
    return text


class Trial(unittest.TestCase):
    def test_home_matrix_and_unknown_fallback(self):
        for name, expected in (
            (ASTRA, ASTRA), ("gpt-6.2-astra", "gpt-6.2-astra"),
            ("gpt-6.2-sol", "gpt-6.2-sol"), ("gpt-6.1-sol", "gpt-6.2-sol"),
            ("gpt-6-astra", "gpt-6.2-astra"), (None, "gpt-6.2-sol"),
            ("unrelated", "gpt-6.2-sol"),
        ):
            for effort in ("medium", "xhigh", None):
                with self.subTest(model=name, effort=effort):
                    raw = routing.rewrite_fields("[agents]\nmax_threads=6\n", (),
                                                 {"model": name, "model_reasoning_effort": effort})
                    new = install.config_with_block(raw)
                    actual = tomllib.loads(new)
                    self.assertEqual(actual["model"], expected)
                    self.assertEqual(actual["model_reasoning_effort"],
                                     "max" if name in (None, "unrelated") or not effort else effort)
                    self.assertEqual(new, install.config_with_block(new))
        with self.assertRaises(ValueError):
            routing.root_settings({"model": ASTRA, "model_reasoning_effort": "invalid"})

    def test_only_released_migration_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            old_home(home)
            before = {p.relative_to(home): p.read_bytes() for p in home.rglob("*") if p.is_file()}
            self.assertEqual(install.plan_routing_environment(home)["status"], "ok")
            report = install.install_routing_environment(home, selected_root=(ASTRA, "xhigh"))
            for k, v in before.items():
                self.assertEqual((Path(report["backup"]) / k).read_bytes(), v, k)
            config = tomllib.loads((home / "config.toml").read_text())
            self.assertEqual((config["model"], config["model_reasoning_effort"]), (ASTRA, "xhigh"))
            self.assertEqual(config["agents"]["deep_reviewer"]["nickname_candidates"], ["Custom"])
            self.assertEqual(config["mcp_servers"], {"local": {"command": "example"}})
            self.assertEqual(config["model_context_window"], 500000)
            self.assertEqual(config["agents"]["default_subagent_model"], ASTRA)
            self.assertEqual(config["agents"]["default_subagent_reasoning_effort"], "medium")
            self.assertTrue((home / "AGENTS.md").read_text().endswith("# End\n"))
            for role in install.AGENT_ROLES:
                path = Path("agents") / f"{role}.toml"
                old = tomllib.loads(before[path].decode())
                new = tomllib.loads((home / path).read_text())
                self.assertEqual(new.pop("model"), ASTRA)
                self.assertEqual(new.pop("model_reasoning_effort"),
                                 "xhigh" if role == "deep_reviewer" else "medium")
                for key in ("model", "model_reasoning_effort"):
                    old.pop(key)
                if role == "deep_reviewer":
                    for key in ("description", "developer_instructions"):
                        old.pop(key)
                        self.assertNotIn("Sol", new.pop(key))
                self.assertEqual(old, new, role)
            self.assertEqual(install.verify_routing_environment(home)["status"], "ok")
            self.assertIsNone(install.install_routing_environment(home, selected_root=(ASTRA, "xhigh"))["backup"])

    def test_old_registration_and_source_normalized_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = old_home(Path(tmp) / "home")
            desktop = sync.without_registration_markers(old).replace(
                'model = "gpt-6.2-astra"', 'model = "gpt-6.3-astra"', 1)
            target = desktop.replace('model_reasoning_effort = "xhigh"', 'model_reasoning_effort = "medium"', 1)
            data = sync.build_desktop_config(old.encode(), target.encode())
            self.assertEqual(sync.build_desktop_config(old.encode(), data), data)
            parsed = tomllib.loads(data.decode())
            self.assertEqual((parsed["model"], parsed["model_reasoning_effort"]), (ASTRA, "medium"))
            self.assertEqual(parsed["agents"]["default_subagent_model"], ASTRA)
            self.assertEqual(parsed["agents"]["deep_reviewer"]["nickname_candidates"], ["Custom"])
            self.assertNotIn("Sol roles", parsed["agents"]["deep_reviewer"]["description"])
            for a, b in ((old, target.replace("Sol roles", "local edit")),
                         (old.replace("Sol roles", "local edit"), target)):
                with self.assertRaises(install.InstallError):
                    sync.build_desktop_config(a.encode(), b.encode())

    def test_role_and_policy_tampering_rejected_without_writes(self):
        for name in ("agents/deep_reviewer.toml", "model-routing.toml", "config.toml"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / "home"
                old_home(home)
                file = home / name
                file.write_text(file.read_text().replace("Sol roles", "user edit") if name == "config.toml"
                                else file.read_text()+"\n# unrelated edit\n")
                before = {f: f.read_bytes() for f in home.rglob("*") if f.is_file()}
                with self.assertRaises(install.InstallError):
                    install.install_routing_environment(home, selected_root=(ASTRA, "xhigh"))
                self.assertEqual(before, {f: f.read_bytes() for f in home.rglob("*") if f.is_file()})

    def test_older_released_template_uses_the_installed_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "source"
            old_home(home, "sol61")
            self.assertEqual(install.plan_routing_environment(home)["status"], "ok")
            role = home / "agents/deep_reviewer.toml"
            original = role.read_bytes()
            role.write_bytes(original.replace(b'gpt-6-astra', b'gpt-6.2-astra'))
            with self.assertRaisesRegex(install.InstallError, "unrelated drift"):
                install.routing_only_candidates(home)
            role.write_bytes(original)
            install.install_routing_environment(home)
            self.assertEqual(install.verify_routing_environment(home)["status"], "ok")

    def test_no_mixed_full_snapshot_or_false_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "source", Path(tmp) / "desktop"
            old_home(a)
            old_home(b)
            for check in (sync.planned_state, sync.verify, sync.run_apply):
                with self.assertRaisesRegex(sync.SyncError, "routing-only"):
                    check(a, b)
            self.assertFalse((b / "backups").exists())
            install.install_routing_environment(a)
            with self.assertRaisesRegex(sync.SyncError, "routing-only"):
                sync.planned_state(a, b)
            install.install_routing_environment(b)
            self.assertFalse(sync.drift_report(a, b)[0])
            f = a / "agents/worker.toml"
            f.write_bytes(f.read_bytes().replace(b'gpt-6.3-astra', b'gpt-6.2-sol'))
            with self.assertRaisesRegex(sync.SyncError, "routing-only"):
                sync.verify(a, b)

    def test_full_sync_never_partially_adopts_unmanaged_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            managed, plain = Path(tmp) / "managed", Path(tmp) / "plain"
            old = old_home(managed)
            install.install_routing_environment(managed)
            (plain / "agents").mkdir(parents=True)
            (plain / "config.toml").write_text(old.split(install.BLOCK_START)[0])
            (plain / "AGENTS.md").write_text("local instructions")
            (plain / "agents/worker.toml").write_bytes((managed / "agents/worker.toml").read_bytes())
            for source, target in ((managed, plain), (plain, managed)):
                before = {f: f.read_bytes() for f in target.rglob("*") if f.is_file()}
                with self.assertRaisesRegex(sync.SyncError, "mixed managed"):
                    sync.run_apply(source, target)
                self.assertEqual(before, {f: f.read_bytes() for f in target.rglob("*") if f.is_file()})

    def test_restore_checks_the_policy_retained_by_the_target_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "source", Path(tmp) / "desktop"
            old_home(a)
            old_home(b)
            old = sync.create_backup(b, "sol")
            for home in (a, b):
                install.install_routing_environment(home)
            before = {f: f.read_bytes() for f in b.rglob("*") if f.is_file()}
            with self.assertRaisesRegex(sync.SyncError, "routing-only"):
                sync.run_restore(a, b, old)
            self.assertEqual(before, {f: f.read_bytes() for f in b.rglob("*") if f.is_file()})
            current = sync.create_backup(b, "astra")
            config = b / "config.toml"
            original = config.read_bytes()
            config.write_bytes(original.replace(b'model_reasoning_effort = "xhigh"',
                                                b'model_reasoning_effort = "high"', 1))
            self.assertNotEqual(original, config.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                sync.run_restore(a, b, current)
            self.assertEqual(original, config.read_bytes())

    def test_restore_protects_retained_profiles_and_concurrent_routing_edits(self):
        for changed in ("custom.config.toml", "model-routing.toml", install.ROUTING_BASELINE, "source"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as tmp:
                a, b = Path(tmp) / "source", Path(tmp) / "desktop"
                for home in (a, b):
                    old_home(home)
                    install.install_routing_environment(home)
                backup = sync.create_backup(b, "compatible")
                config = b / "config.toml"
                config.write_bytes(config.read_bytes() + b"\n# local edit\n")
                before = sync.snapshot_hashes(b)
                original = sync.create_backup

                def edit_after_backup(home, label):
                    path = original(home, label)
                    file = a / "model-routing.toml" if changed == "source" else b / changed
                    file.write_bytes(file.read_bytes() + b"\n# concurrent edit\n")
                    return path

                if changed == "custom.config.toml":
                    (b / changed).write_text('model="independent"\n')
                    with self.assertRaisesRegex(sync.SyncError, "Retained routing conflict"):
                        sync.run_restore(a, b, backup)
                else:
                    with patch.object(sync, "create_backup", side_effect=edit_after_backup):
                        with self.assertRaisesRegex(sync.SyncError, "changed"):
                            sync.run_restore(a, b, backup)
                after = sync.snapshot_hashes(b)
                for key in ("config.toml", "AGENTS.md", "agents"):
                    self.assertEqual(before[key], after[key])
