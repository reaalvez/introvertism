"""Smoke and contract verification tests for the SchedWeave backend scaffold."""

import unittest

from fastapi.testclient import TestClient

from app.core.crypto import (
    AES256GCMCipher,
    EncryptionContext,
    decode_key_material,
    generate_key_b64,
)
from app.core.exceptions import EncryptionError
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

        self.assertNotEqual(blob_a, blob_b)  # Fresh random 96-bit nonce every time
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


class TestScaffoldAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.client = TestClient(self.app)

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

    def test_prd_v1_routes_registered_in_openapi(self) -> None:
        schema = self.app.openapi()
        paths = set(schema["paths"].keys())
        expected_prd_paths = {
            "/api/v1/imports/preview",
            "/api/v1/imports/commit",
            "/api/v1/terms/{term_id}/instances",
            "/api/v1/solver-runs",
            "/api/v1/solver-runs/{run_id}",
            "/api/v1/solver-runs/{run_id}/cancel",
            "/api/v1/schedules/{version_id}",
            "/api/v1/schedules/{version_id}/overrides",
            "/api/v1/schedules/{version_id}/submit-review",
            "/api/v1/schedules/{version_id}/approve",
            "/api/v1/schedules/{version_id}/publish",
            "/api/v1/disruptions",
            "/api/v1/repairs",
            "/api/v1/repairs/{run_id}/diff",
            "/api/v1/exports/{version_id}.xlsx",
            "/api/v1/experiments",
        }
        self.assertTrue(expected_prd_paths.issubset(paths))

    def test_scaffold_route_returns_structured_501(self) -> None:
        res = self.client.get("/api/v1/catalog/courses")
        self.assertEqual(res.status_code, 501)
        self.assertEqual(res.json()["error"]["code"], "NOT_IMPLEMENTED")

    def test_protected_route_requires_bearer_token(self) -> None:
        res = self.client.get("/api/v1/terms")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHORIZED")


if __name__ == "__main__":
    unittest.main()
