from flask import Blueprint, request, jsonify
from database import get_db, row_to_dict, rows_to_list
from services.artchicago import fetch_artwork, ArtInstituteError

projects_bp = Blueprint("projects", __name__)

def _project_or_404(conn, project_id):
    row = conn.execute(
        "SELECT * FROM travel_projects WHERE id = ?", (project_id,)
    ).fetchone()
    if row is None:
        return None, (jsonify({"error": "Project not found."}), 404)
    return row_to_dict(row), None

def _enrich_project(conn, project: dict) -> dict:
    places = conn.execute(
        "SELECT * FROM project_places WHERE project_id = ? ORDER BY created_at",
        (project["id"],),
    ).fetchall()
    project["places"] = rows_to_list(places)
    project["places_count"] = len(places)
    return project

def _validate_project_body(data: dict, require_name=True):
    errors = {}
    name = data.get("name", "").strip()
    if require_name and not name:
        errors["name"] = "Name is required."
    elif name and len(name) > 200:
        errors["name"] = "Name must be 200 characters or fewer."

    description = data.get("description")
    if description is not None and len(str(description)) > 1000:
        errors["description"] = "Description must be 1000 characters or fewer."

    start_date = data.get("start_date")
    if start_date:
        import re
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(start_date)):
            errors["start_date"] = "start_date must be in YYYY-MM-DD format."

    return errors

@projects_bp.route("/projects", methods=["POST"])
def create_project():
    data = request.get_json(silent=True) or {}

    errors = _validate_project_body(data, require_name=True)
    if errors:
        return jsonify({"error": "Validation failed.", "details": errors}), 422

    place_ids = data.get("place_ids", [])
    if not isinstance(place_ids, list):
        return jsonify({"error": "place_ids must be an array."}), 422
    if len(place_ids) > 10:
        return jsonify({"error": "A project can contain at most 10 places."}), 422

    seen = set()
    unique_ids = []
    for pid in place_ids:
        sid = str(pid)
        if sid not in seen:
            seen.add(sid)
            unique_ids.append(sid)

    fetched_places = []
    for eid in unique_ids:
        try:
            place = fetch_artwork(eid)
        except ArtInstituteError as exc:
            return jsonify({"error": str(exc)}), 422
        fetched_places.append(place)

    conn = get_db()
    try:
        cursor = conn.execute(
            """INSERT INTO travel_projects (name, description, start_date)
               VALUES (?, ?, ?)""",
            (
                data["name"].strip(),
                data.get("description"),
                data.get("start_date"),
            ),
        )
        project_id = cursor.lastrowid

        for place in fetched_places:
            conn.execute(
                """INSERT INTO project_places
                       (project_id, external_id, title, artist, image_url)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    project_id,
                    place["external_id"],
                    place["title"],
                    place.get("artist"),
                    place.get("image_url"),
                ),
            )

        conn.commit()
        project = row_to_dict(
            conn.execute(
                "SELECT * FROM travel_projects WHERE id = ?", (project_id,)
            ).fetchone()
        )
        project = _enrich_project(conn, project)
    finally:
        conn.close()

    return jsonify(project), 201


@projects_bp.route("/projects", methods=["GET"])
def list_projects():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM travel_projects ORDER BY created_at DESC"
        ).fetchall()
        projects = []
        for row in rows:
            p = row_to_dict(row)
            p = _enrich_project(conn, p)
            projects.append(p)
    finally:
        conn.close()

    return jsonify({"projects": projects, "total": len(projects)}), 200

@projects_bp.route("/projects/<int:project_id>", methods=["GET"])
def get_project(project_id):
    conn = get_db()
    try:
        project, err = _project_or_404(conn, project_id)
        if err:
            return err
        project = _enrich_project(conn, project)
    finally:
        conn.close()

    return jsonify(project), 200

@projects_bp.route("/projects/<int:project_id>", methods=["PUT"])
def update_project(project_id):
    data = request.get_json(silent=True) or {}

    errors = _validate_project_body(data, require_name=False)
    if errors:
        return jsonify({"error": "Validation failed.", "details": errors}), 422

    conn = get_db()
    try:
        project, err = _project_or_404(conn, project_id)
        if err:
            return err

        name = data.get("name", project["name"]).strip() or project["name"]
        description = data.get("description", project["description"])
        start_date = data.get("start_date", project["start_date"])

        conn.execute(
            """UPDATE travel_projects
               SET name = ?, description = ?, start_date = ?,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (name, description, start_date, project_id),
        )
        conn.commit()

        project = row_to_dict(
            conn.execute(
                "SELECT * FROM travel_projects WHERE id = ?", (project_id,)
            ).fetchone()
        )
        project = _enrich_project(conn, project)
    finally:
        conn.close()

    return jsonify(project), 200

@projects_bp.route("/projects/<int:project_id>", methods=["DELETE"])
def delete_project(project_id):
    conn = get_db()
    try:
        project, err = _project_or_404(conn, project_id)
        if err:
            return err

        visited_count = conn.execute(
            """SELECT COUNT(*) as cnt FROM project_places
               WHERE project_id = ? AND is_visited = 1""",
            (project_id,),
        ).fetchone()["cnt"]

        if visited_count > 0:
            return jsonify(
                {
                    "error": "Cannot delete a project that has visited places.",
                    "visited_places": visited_count,
                }
            ), 409

        conn.execute("DELETE FROM project_places WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM travel_projects WHERE id = ?", (project_id,))
        conn.commit()
    finally:
        conn.close()

    return jsonify({"message": "Project deleted successfully."}), 200