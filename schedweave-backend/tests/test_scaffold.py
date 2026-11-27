"""End-to-end crypto, contract, and live seeded API tests for SchedWeave backend."""

import unittest

from fastapi.testclient import TestClient

from app.core.crypto import (
    AES256GCMCipher,
    EncryptionContext,
    decode_key_material,
    generate_key_b64,
)
from app.core.exceptions import EncryptionError
from app.db.seed import DEFAULT_DEV_PASSWORD, seed_database
from app.main import create_app


class TestAES256GCMCipher(unittest.TestCase):
    def setUp(self) -> None:
        self.key_v1 = decode_key_material(generate_key_b64())
        self.key_v2 = decode_key_material(generate_key_b64())
        self.cipher = AES256GCMCipher(active_key_id="v1", master_keys={"v1": self.key_v1})

    def test_encrypt_decrypt_json_roundtrip_and_nonce_uniqueness(self) -> None:
        ctx = EncryptionContext(table="faculty", column="encrypted_payload", record_id=42)
        payload = {"full_name": "Dr. Maria Santos", "max_units": 21.0}

        blob_a = self.cipher.encrypt_json(payload, context=ctx)
        blob_b = self.cipher.encrypt_json(payload, context=ctx)

        self.assertNotEqual(blob_a, blob_b)
        self.assertEqual(self.cipher.decrypt_json(blob_a, context=ctx), payload)
        self.assertEqual(self.cipher.decrypt_json(blob_b, context=ctx), payload)

    def test_aad_tamper_detection(self) -> None:
        ctx_owner = EncryptionContext(table="faculty_preferences", column="encrypted_payload", record_id=1)
        ctx_other = EncryptionContext(table="faculty_preferences", column="encrypted_payload", record_id=2)

        envelope = self.cipher.encrypt_text("Prefer Tuesday off", context=ctx_owner)
        with self.assertRaises(EncryptionError):
            self.cipher.decrypt_text(envelope, context=ctx_other)

    def test_key_rotation_decrypts_older_key(self) -> None:
        ctx = EncryptionContext(table="users", column="encrypted_payload", record_id=7)
        blob_v1 = self.cipher.encrypt_json({"email": "admin@prmsu.edu.ph"}, context=ctx)

        rotated = AES256GCMCipher(
            active_key_id="v2",
            master_keys={"v1": self.key_v1, "v2": self.key_v2},
        )
        self.assertEqual(rotated.decrypt_json(blob_v1, context=ctx), {"email": "admin@prmsu.edu.ph"})

    def test_blind_index_is_deterministic_and_scoped(self) -> None:
        idx1 = self.cipher.blind_index("Admin@PRMSU.edu.ph ", purpose="users.email")
        idx2 = self.cipher.blind_index("admin@prmsu.edu.ph", purpose="users.email")
        idx_other = self.cipher.blind_index("admin@prmsu.edu.ph", purpose="courses.code")
        self.assertEqual(idx1, idx2)
        self.assertNotEqual(idx1, idx_other)


class TestLiveSeededAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        seed_database()
        cls.app = create_app()
        cls.client = TestClient(cls.app)

        login_res = cls.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@prmsu.edu.ph", "password": DEFAULT_DEV_PASSWORD},
        )
        assert login_res.status_code == 200, login_res.text
        cls.admin_token = login_res.json()["access_token"]
        cls.admin_headers = {"Authorization": f"Bearer {cls.admin_token}"}

        fac_login = cls.client.post(
            "/api/v1/auth/login",
            json={"email": "msantos@prmsu.edu.ph", "password": DEFAULT_DEV_PASSWORD},
        )
        assert fac_login.status_code == 200, fac_login.text
        cls.faculty_headers = {"Authorization": f"Bearer {fac_login.json()['access_token']}"}

    def test_root_and_health_endpoints(self) -> None:
        root_res = self.client.get("/")
        self.assertEqual(root_res.status_code, 200)
        self.assertEqual(root_res.json()["encryption"], "AES-256-GCM")

        health_res = self.client.get("/api/v1/health")
        self.assertEqual(health_res.status_code, 200)
        body = health_res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["timezone"], "Asia/Manila")
        self.assertIn("AES-256-GCM", body["encryption"])

    def test_protected_route_requires_bearer_token(self) -> None:
        res = self.client.get("/api/v1/terms")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHORIZED")

    def test_dashboard_audit_and_notifications(self) -> None:
        overview = self.client.get("/api/v1/dashboard/overview", headers=self.admin_headers)
        self.assertEqual(overview.status_code, 200, overview.text)
        self.assertGreater(overview.json()["metrics"]["placed_events"], 0)
        self.assertIsNotNone(overview.json()["active_solver_job"])

        readiness = self.client.get("/api/v1/dashboard/readiness", headers=self.admin_headers)
        self.assertEqual(readiness.status_code, 200, readiness.text)
        self.assertEqual(len(readiness.json()["steps"]), 5)

        activity = self.client.get("/api/v1/dashboard/activity", headers=self.admin_headers)
        self.assertEqual(activity.status_code, 200)
        self.assertGreaterEqual(len(activity.json()), 4)

        audit = self.client.get("/api/v1/audit/events", headers=self.admin_headers)
        self.assertEqual(audit.status_code, 200)

        notifs = self.client.get("/api/v1/notifications", headers=self.admin_headers)
        self.assertEqual(notifs.status_code, 200)
        self.assertGreaterEqual(len(notifs.json()), 1)

    def test_terms_catalog_faculty_rooms_and_policies(self) -> None:
        terms = self.client.get("/api/v1/terms", headers=self.admin_headers)
        self.assertEqual(terms.status_code, 200)
        self.assertGreaterEqual(len(terms.json()), 3)
        active_term = terms.json()[0]
        term_id = active_term["id"]

        instances = self.client.get(f"/api/v1/terms/{term_id}/instances", headers=self.admin_headers)
        self.assertEqual(instances.status_code, 200)
        self.assertGreaterEqual(len(instances.json()), 1)

        for path in (
            "/api/v1/catalog/departments",
            "/api/v1/catalog/programs",
            "/api/v1/catalog/courses",
            "/api/v1/catalog/sections",
            "/api/v1/catalog/offerings",
            "/api/v1/faculty",
            "/api/v1/rooms",
            "/api/v1/policies",
        ):
            res = self.client.get(path, headers=self.admin_headers)
            self.assertEqual(res.status_code, 200, f"{path}: {res.text}")
            self.assertGreater(len(res.json()), 0, f"{path} returned empty list")

    def test_schedules_solver_runs_repairs_diagnostics_analytics_benchmarks_portal(self) -> None:
        terms = self.client.get("/api/v1/terms", headers=self.admin_headers).json()
        term_id = terms[0]["id"]

        # Schedules & versions & CSV export
        detail = self.client.get("/api/v1/schedules/active/detail", headers=self.admin_headers)
        self.assertEqual(detail.status_code, 200, detail.text)
        version_id = detail.json()["version"]["id"]
        self.assertGreater(len(detail.json()["events"]), 0)

        exp_meta = self.client.get(f"/api/v1/exports/{version_id}.xlsx", headers=self.admin_headers)
        self.assertEqual(exp_meta.status_code, 200, exp_meta.text)
        csv_dl = self.client.get(f"/api/v1/exports/{version_id}/download.csv", headers=self.admin_headers)
        self.assertEqual(csv_dl.status_code, 200)
        self.assertIn("Course Code", csv_dl.text)

        # Solver runs & metrics
        runs = self.client.get("/api/v1/solver-runs", headers=self.admin_headers)
        self.assertEqual(runs.status_code, 200)
        self.assertGreater(len(runs.json()), 0)
        feasible_run = next((r for r in runs.json() if r["status"] in ("FEASIBLE", "OPTIMAL")), runs.json()[0])
        metrics = self.client.get(f"/api/v1/solver-runs/{feasible_run['id']}/metrics", headers=self.admin_headers)
        self.assertEqual(metrics.status_code, 200)
        self.assertGreater(len(metrics.json()), 0)

        # Disruptions & diagnostics
        dis = self.client.get("/api/v1/disruptions", headers=self.admin_headers)
        self.assertEqual(dis.status_code, 200, dis.text)
        self.assertIsNotNone(dis.json()["baseline"])

        diag = self.client.get("/api/v1/diagnostics/active/summary", headers=self.admin_headers)
        self.assertEqual(diag.status_code, 200, diag.text)
        self.assertGreater(len(diag.json()["conflict_rule_groups"]), 0)

        precheck = self.client.post(f"/api/v1/diagnostics/precheck/{term_id}", headers=self.admin_headers)
        self.assertEqual(precheck.status_code, 200)

        # Analytics
        for path in (
            "/api/v1/analytics/summary",
            "/api/v1/analytics/workload",
            "/api/v1/analytics/room-utilization",
            "/api/v1/analytics/conflict-heatmap",
        ):
            res = self.client.get(path, headers=self.admin_headers)
            self.assertEqual(res.status_code, 200, f"{path}: {res.text}")

        # Experiments & CSV export
        exps = self.client.get("/api/v1/experiments", headers=self.admin_headers)
        self.assertEqual(exps.status_code, 200, exps.text)
        self.assertGreater(len(exps.json()), 0)
        exp_id = exps.json()[0]["id"]
        exp_csv = self.client.get(f"/api/v1/exports/experiments/{exp_id}/download.csv", headers=self.admin_headers)
        self.assertEqual(exp_csv.status_code, 200)
        self.assertIn("Algorithm", exp_csv.text)

        # Faculty Portal — strictly scoped to each authenticated user's own linked faculty profile
        for path in (
            "/api/v1/portal/schedule",
            "/api/v1/portal/workload",
            "/api/v1/portal/preferences",
            "/api/v1/portal/requests",
        ):
            res = self.client.get(path, headers=self.faculty_headers)
            self.assertEqual(res.status_code, 200, f"{path}: {res.text}")

        fac_portal = self.client.get("/api/v1/portal/schedule", headers=self.faculty_headers).json()
        self.assertEqual(fac_portal["profile"]["full_name"], "Dr. Maria Santos")

        admin_portal = self.client.get("/api/v1/portal/schedule", headers=self.admin_headers).json()
        self.assertEqual(admin_portal["profile"]["full_name"], "Admin Scheduler")

        # Global search & X-Term-Id context switching
        search_res = self.client.get("/api/v1/search?q=ICT", headers=self.admin_headers)
        self.assertEqual(search_res.status_code, 200, search_res.text)
        self.assertGreater(len(search_res.json()["results"]), 0)

        if len(terms) > 1:
            second_term_id = terms[1]["id"]
            switched = self.client.get(
                "/api/v1/dashboard/overview",
                headers={**self.admin_headers, "X-Term-Id": str(second_term_id)},
            )
            self.assertEqual(switched.status_code, 200, switched.text)
            self.assertEqual(switched.json()["term_id"], second_term_id)

    def test_durable_worker_queue_and_cancellation(self) -> None:
        from app.worker.runner import process_one_job

        terms = self.client.get("/api/v1/terms", headers=self.admin_headers).json()
        term_id = terms[0]["id"]
        insts = self.client.get(f"/api/v1/terms/{term_id}/instances", headers=self.admin_headers).json()
        inst_id = insts[0]["id"]

        # Enqueue a run and verify it starts QUEUED, then let the durable worker process it to FEASIBLE
        queued_res = self.client.post(
            "/api/v1/solver-runs",
            headers=self.admin_headers,
            json={
                "term_id": term_id,
                "instance_id": inst_id,
                "algorithm": "joint_cpsat_alns",
                "seed": 777,
                "allocated_time_seconds": 60,
            },
        )
        self.assertEqual(queued_res.status_code, 200, queued_res.text)
        run_id = queued_res.json()["id"]
        self.assertEqual(queued_res.json()["status"], "QUEUED")

        outcome = process_one_job(worker_id="test-worker", step_delay_seconds=0.0)
        self.assertIsNotNone(outcome)
        assert outcome is not None
        self.assertEqual(outcome[0], "solver_run")
        self.assertEqual(outcome[1], run_id)
        self.assertIn(outcome[2], ("FEASIBLE", "OPTIMAL"))

        finished = self.client.get(f"/api/v1/solver-runs/{run_id}", headers=self.admin_headers)
        self.assertEqual(finished.status_code, 200)
        self.assertIn(finished.json()["status"], ("FEASIBLE", "OPTIMAL"))
        self.assertTrue(finished.json()["is_independently_validated"])
        self.assertEqual(finished.json()["validated_hard_conflicts"], 0)

        # Enqueue another run and immediately cancel it
        cancel_target = self.client.post(
            "/api/v1/solver-runs",
            headers=self.admin_headers,
            json={
                "term_id": term_id,
                "instance_id": inst_id,
                "algorithm": "joint_cpsat",
                "seed": 778,
                "allocated_time_seconds": 60,
            },
        ).json()
        cancel_res = self.client.post(
            f"/api/v1/solver-runs/{cancel_target['id']}/cancel",
            headers=self.admin_headers,
        )
        self.assertEqual(cancel_res.status_code, 200)
        cancelled_run = self.client.get(
            f"/api/v1/solver-runs/{cancel_target['id']}",
            headers=self.admin_headers,
        ).json()
        self.assertEqual(cancelled_run["status"], "CANCELLED")

    def test_rbac_enforcement_xlsx_export_and_request_queue(self) -> None:
        # Faculty must be forbidden (403) from admin-only / coordinator-only write routes
        forbidden_room = self.client.post(
            "/api/v1/rooms",
            headers=self.faculty_headers,
            json={"code": "UNAUTH-1", "room_type": "Lecture Room", "capacity": 30, "building": "Test"},
        )
        self.assertEqual(forbidden_room.status_code, 403)
        self.assertEqual(forbidden_room.json()["error"]["code"], "FORBIDDEN")

        forbidden_queue = self.client.get("/api/v1/faculty/requests", headers=self.faculty_headers)
        self.assertEqual(forbidden_queue.status_code, 403)

        # Admin can view the faculty change request review queue
        admin_queue = self.client.get("/api/v1/faculty/requests", headers=self.admin_headers)
        self.assertEqual(admin_queue.status_code, 200, admin_queue.text)
        self.assertGreaterEqual(len(admin_queue.json()), 1)

        # True .xlsx export streams valid OpenXML zip bytes (PK header)
        detail = self.client.get("/api/v1/schedules/active/detail", headers=self.admin_headers).json()
        vid = detail["version"]["id"]
        xlsx_res = self.client.get(f"/api/v1/exports/{vid}/download.xlsx", headers=self.admin_headers)
        self.assertEqual(xlsx_res.status_code, 200)
        self.assertTrue(xlsx_res.content.startswith(b"PK"))

    def test_live_ortools_repair_diagnostics_and_benchmark_worker(self) -> None:
        from app.worker.runner import process_one_job

        terms = self.client.get("/api/v1/terms", headers=self.admin_headers).json()
        term_id = terms[0]["id"]

        # 1. Real OR-Tools CP-SAT assumption-core diagnosis on active term
        diag_res = self.client.post(f"/api/v1/diagnostics/{term_id}/diagnose", headers=self.admin_headers)
        self.assertEqual(diag_res.status_code, 200, diag_res.text)
        self.assertIn(diag_res.json()["diagnostic_status"], ("PRECHECK_FAILED", "PROVEN_INFEASIBLE", "UNKNOWN_TIME_LIMIT"))

        # 2. Real OR-Tools minimal-change repair on a declared RoomClosure disruption
        dis_ctx = self.client.get("/api/v1/disruptions", headers=self.admin_headers).json()
        baseline_id = dis_ctx["baseline"]["id"]
        room_id = dis_ctx["rooms"][0]["id"]
        dis_res = self.client.post(
            "/api/v1/disruptions",
            headers=self.admin_headers,
            json={
                "term_id": term_id,
                "baseline_version_id": baseline_id,
                "disruption_type": "RoomClosure",
                "affected_resource_ids": [room_id],
                "notes": "Live OR-Tools repair test closure",
            },
        )
        self.assertEqual(dis_res.status_code, 200, dis_res.text)
        disruption_id = dis_res.json()["id"]

        repair_res = self.client.post(
            "/api/v1/repairs",
            headers=self.admin_headers,
            json={
                "disruption_id": disruption_id,
                "baseline_version_id": baseline_id,
                "allocated_time_seconds": 15,
                "seed": 42,
            },
        )
        self.assertEqual(repair_res.status_code, 200, repair_res.text)
        self.assertIn("candidate_version_id", repair_res.json())

        # 3. Real OR-Tools + GA paired-seed benchmark experiment via durable worker
        insts = self.client.get(f"/api/v1/terms/{term_id}/instances", headers=self.admin_headers).json()
        inst_id = insts[0]["id"]
        exp_res = self.client.post(
            "/api/v1/experiments",
            headers=self.admin_headers,
            json={
                "term_id": term_id,
                "instance_id": inst_id,
                "name": "Live Solver Engine Verification",
                "experiment_code": "E1",
                "algorithms": ["joint_cpsat", "phased_cpsat", "plain_ga"],
                "seeds": [42],
                "time_limit_seconds": 15,
            },
        )
        self.assertEqual(exp_res.status_code, 200, exp_res.text)
        exp_id = exp_res.json()["id"]

        # Drain any queued job until our experiment completes
        for _ in range(5):
            outcome = process_one_job(worker_id="bench-test-worker", step_delay_seconds=0.0)
            if outcome and outcome[0] == "experiment" and outcome[1] == exp_id:
                self.assertEqual(outcome[2], "Completed")
                break

        results = self.client.get(f"/api/v1/experiments/{exp_id}/results", headers=self.admin_headers)
        self.assertEqual(results.status_code, 200, results.text)
        self.assertEqual(results.json()["status"], "Completed")
        self.assertEqual(results.json()["completed_runs"], 3)


if __name__ == "__main__":
    unittest.main()
