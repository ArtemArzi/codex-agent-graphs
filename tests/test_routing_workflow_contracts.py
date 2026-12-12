"""Ensure published routing examples are accepted by released controllers."""
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("research_routing_example_test", ROOT / "skills/research/scripts/research_graph.py")
graph = importlib.util.module_from_spec(spec)
spec.loader.exec_module(graph)


class RoutingWorkflowContractTests(unittest.TestCase):
    def test_native_auxiliary_verdict_cannot_impersonate_controller_acceptance(self):
        task_spec = importlib.util.spec_from_file_location(
            "task_routing_contract_test", ROOT / "skills/task-delivery/scripts/task_graph.py")
        task_graph = importlib.util.module_from_spec(task_spec)
        task_spec.loader.exec_module(task_graph)
        for mode in ("plan", "implement", "full"):
            with self.subTest(mode=mode):
                work = {"sha256": "work-digest", "plan_digest": "plan-digest",
                        "implementation_digest": "candidate-digest"}
                state = {"task_id": "TD-123", "mode": mode,
                         "nodes": {"work": {"receipts": [work]}}}
                artifact = {"schema_version": 3, "task_id": "TD-123", "mode": mode,
                            "work_sha256": work["sha256"], "plan_digest": work["plan_digest"],
                            "implementation_digest": work["implementation_digest"],
                            "verdict": "pass", "checked_claims": ["fixture candidate checked"],
                            "residual_risks": [], "repair_list": [],
                            "reviewer_receipt": "fixture-native-review",
                            "reviewer_role": "block_reviewer"}
                with self.assertRaisesRegex(task_graph.GraphError, "Verifier требует роль"):
                    task_graph.validate_verification(state, artifact, "succeeded")
                legacy = {**state, "graph_version": "3.9.2", "profile": "light"}
                with self.assertRaisesRegex(task_graph.GraphError, "Verifier требует роль"):
                    task_graph.validate_verification(legacy, artifact, "succeeded")
                for version in ("3.10.0", "3.11.0"):
                    with self.subTest(version=version):
                        current = {**state, "graph_version": version, "profile": "light"}
                        task_graph.validate_verification(current, artifact, "succeeded")
                        current.pop("profile")
                        with self.assertRaisesRegex(task_graph.GraphError, "Verifier требует роль"):
                            task_graph.validate_verification(current, artifact, "succeeded")
                artifact["reviewer_role"] = (
                    "task_plan_reviewer" if mode == "plan" else "task_result_reviewer")
                task_graph.validate_verification(legacy, artifact, "succeeded")

    def test_delivery_accepts_only_matching_completed_research(self):
        spec = importlib.util.spec_from_file_location(
            "delivery_research_test", ROOT / "skills/task-delivery/scripts/task_graph.py")
        delivery = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(delivery)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory).resolve()
            run = Path(graph.initialize("Check the policy", str(workspace), "report.md")["data"]["run_dir"])
            report = workspace / "report.md"
            report.write_text("# Answer\n\n" + "An evidence-backed decision from the current documentation. " * 5
                              + "[Source](https://example.com/primary-source)\n\n## Confidence and gaps\n\nNo known gaps.")
            text = (ROOT / "skills/research/references/control-artifact.md").read_text()
            work = run / "research.json"
            work.write_text(re.search(r"```json\n(.*?)\n```", text, re.S).group(1))
            graph.record_node(run, "work", str(work), "succeeded")
            receipt = {"kind": "research", "run_id": run.name, "path": "report.md",
                       "sha256": graph.sha256_file(report), "finding": "Checked the current policy."}

            def validate(**changes):
                delivery.validate_research({"internal": ["repository"], "external": {
                    "status": "used", "receipt": {**receipt, **changes}}}, root=workspace)

            with self.assertRaisesRegex(delivery.GraphError, "incomplete"):
                validate()
            graph.complete_run(run)
            validate()
            for delta in ({"run_id": "../unsafe"}, {"run_id": "f" * 16}, {"sha256": "0" * 64},
                          {"path": "../report.md"}, {"path": "another.md"}):
                with self.subTest(delta=delta), self.assertRaises(delivery.GraphError):
                    validate(**delta)
            state_path = run / "state.json"
            state = json.loads(state_path.read_text())
            for delta in ({"workspace": str(workspace.parent)}, {"nodes": {}},
                          {"status": "running"}, {"run_id": "0000000000000000"}):
                with self.subTest(delta=delta), self.assertRaises(delivery.GraphError):
                    state_path.write_text(json.dumps({**state, **delta}))
                    validate()
            state_path.write_text(json.dumps(state))
            report.write_text("substituted report")
            with self.assertRaisesRegex(delivery.GraphError, "research receipt"):
                validate()

    def test_research_documented_fast_examples_and_deep_route_validate(self):
        for reference in ("control-artifact.md", "source-policy.md"):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory() as directory:
                workspace = Path(directory)
                initialized = graph.initialize("Validate the documented receipt", str(workspace), "report.md")
                run = Path(initialized["data"]["run_dir"])
                text = (ROOT / "skills/research/references" / reference).read_text()
                example = json.loads(re.search(r"```json\n(.*?)\n```", text, re.S).group(1))
                urls = [source["url"] if isinstance(source, dict) else source for source in example["sources"]]
                (workspace / "report.md").write_text(
                    "A bounded fixture report whose explicit claims can be checked against the declared primary sources. " * 3
                    + " ".join(f"[Source]({url})" for url in urls) + "\n")
                artifact = run / "research.json"
                artifact.write_text(json.dumps(example))
                errors, _ = graph.validate_work(artifact, graph.load_state(run), "succeeded")
                self.assertEqual(errors, [])
                self.assertEqual(example["agents"], [])
                self.assertEqual(example["verification"], "self")
                deep = {**example, "mode": "deep", "verification": "independent", "agents": ["research_scout"]}
                artifact.write_text(json.dumps(deep))
                errors, _ = graph.validate_work(artifact, graph.load_state(run), "verify")
                self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
