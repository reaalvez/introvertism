from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.security import get_allowed_pages
from app.services.db_helpers import decrypt_row, get_active_term_id

router = APIRouter(prefix="/search", tags=["Global Search"])


@router.get("", summary="Search decrypted courses, programs, sections, faculty, rooms, and terms")
def global_search(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    q: str = "",
) -> dict[str, Any]:
    needle = q.strip().lower()
    allowed = set(get_allowed_pages(principal.role))

    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        results: list[dict[str, Any]] = []

        if not needle:
            return {"query": q, "term_id": term_id, "results": []}

        if "catalog" in allowed and len(results) < 25:
            cur.execute("SELECT id, encrypted_payload FROM courses ORDER BY id ASC;")
            for row in cur.fetchall():
                if len(results) >= 25:
                    break
                cid = int(row["id"])
                data = decrypt_row(cipher, "courses", cid, row["encrypted_payload"])
                hay = f"{data.get('code', '')} {data.get('title', '')} {data.get('required_room_type', '')}".lower()
                if needle in hay:
                    results.append(
                        {
                            "kind": "Course",
                            "id": cid,
                            "title": f"{data.get('code', '')} — {data.get('title', '')}",
                            "subtitle": f"{data.get('units', 3)} units · {data.get('required_room_type', '')}",
                            "page": "catalog",
                        }
                    )

            if len(results) < 25:
                cur.execute("SELECT id, encrypted_payload FROM programs ORDER BY id ASC;")
                for row in cur.fetchall():
                    if len(results) >= 25:
                        break
                    pid = int(row["id"])
                    data = decrypt_row(cipher, "programs", pid, row["encrypted_payload"])
                    hay = f"{data.get('code', '')} {data.get('name', '')}".lower()
                    if needle in hay:
                        results.append(
                            {
                                "kind": "Program",
                                "id": pid,
                                "title": f"{data.get('code', '')} — {data.get('name', '')}",
                                "subtitle": str(data.get("degree_level", "Undergraduate")),
                                "page": "catalog",
                            }
                        )

            if len(results) < 25:
                cur.execute(
                    "SELECT id, year_level, encrypted_payload FROM sections WHERE term_id = %s ORDER BY id ASC;",
                    (term_id,),
                )
                for row in cur.fetchall():
                    if len(results) >= 25:
                        break
                    sid = int(row["id"])
                    data = decrypt_row(cipher, "sections", sid, row["encrypted_payload"])
                    hay = f"{data.get('name', '')} year {row['year_level']}".lower()
                    if needle in hay:
                        results.append(
                            {
                                "kind": "Section",
                                "id": sid,
                                "title": str(data.get("name", "")),
                                "subtitle": f"Year {row['year_level']} · {data.get('expected_size', 35)} students",
                                "page": "catalog",
                            }
                        )

        if "faculty" in allowed and len(results) < 25:
            cur.execute("SELECT id, availability_status, encrypted_payload FROM faculty ORDER BY id ASC;")
            for row in cur.fetchall():
                if len(results) >= 25:
                    break
                fid = int(row["id"])
                data = decrypt_row(cipher, "faculty", fid, row["encrypted_payload"])
                hay = f"{data.get('full_name', '')} {data.get('employee_code', '')} {data.get('specialization', '')}".lower()
                if needle in hay:
                    results.append(
                        {
                            "kind": "Faculty",
                            "id": fid,
                            "title": str(data.get("full_name", "")),
                            "subtitle": f"{data.get('employee_code', '')} · {row['availability_status']}",
                            "page": "faculty",
                        }
                    )

        if "rooms" in allowed and len(results) < 25:
            cur.execute("SELECT id, encrypted_payload FROM rooms ORDER BY id ASC;")
            for row in cur.fetchall():
                if len(results) >= 25:
                    break
                rid = int(row["id"])
                data = decrypt_row(cipher, "rooms", rid, row["encrypted_payload"])
                hay = f"{data.get('code', '')} {data.get('room_type', '')} {data.get('building', '')}".lower()
                if needle in hay:
                    results.append(
                        {
                            "kind": "Room",
                            "id": rid,
                            "title": str(data.get("code", "")),
                            "subtitle": f"{data.get('room_type', '')} · {data.get('building', '')} (cap {data.get('capacity', 0)})",
                            "page": "rooms",
                        }
                    )

        if "terms" in allowed and len(results) < 25:
            cur.execute("SELECT id, is_active, is_archived, encrypted_payload FROM terms ORDER BY id ASC;")
            for row in cur.fetchall():
                if len(results) >= 25:
                    break
                tid = int(row["id"])
                data = decrypt_row(cipher, "terms", tid, row["encrypted_payload"])
                hay = f"{data.get('code', '')} {data.get('label', '')} {data.get('semester', '')}".lower()
                if needle in hay:
                    results.append(
                        {
                            "kind": "Term",
                            "id": tid,
                            "title": f"{data.get('label', '')} · {data.get('semester', '')}",
                            "subtitle": "Active term" if row["is_active"] else ("Archived term" if row["is_archived"] else str(data.get("code", ""))),
                            "page": "terms",
                        }
                    )

    return {
        "query": q,
        "term_id": term_id,
        "results": results[:25],
    }
