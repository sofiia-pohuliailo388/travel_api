from flask import Blueprint, request, jsonify
from database import get_db, row_to_dict, rows_to_list
from services.artchicago import fetch_artwork, ArtInstituteError

places_bp = Blueprint("places", __name__)

MAX_PLACES = 10

def _project_or_404(conn, project_id):
    row = conn.execute(
        "SELECT * FROM travel_projects WHERE id = ?", (project_id,)
    ).fetchone()
    if row is None:
        return None, (jsonify({"error": "Project not found."}), 404)
    return row_to_dict(row), None


def _place_or_404(conn, project_id, place_id):
    row = conn.execute(
        "SELECT * FROM project_places WHERE id = ? AND project_id = ?",
        (place_id, project_id),
    ).fetchone()
    if row is None:
        return None, (
            jsonify({"error": "Place not found in this project."}), 404
        )
    return row_to_dict(row), None


def _sync_completion(conn, project_id):
    """Mark project as completed if all places are visited."""
    counts = conn.execute(
        """SELECT
               COUNT(*) as total,
               SUM(is_visited) as visited
           FROM project_places
           WHERE project_id = ?""",
        (project_id,),
    ).fetchone()

    total = counts["total"] or 0
    visited = counts["visited"] or 0
    is_completed = 1 if total > 0 and visited == total else 0

    conn.execute(
        "UPDATE travel_projects SET is_completed = ?, updated_at = datetime('now') WHERE id = ?",
        (is_completed, project_id),
    )

@places_bp.route("/projects/<int:project_id>/places", methods=["POST"])
def add_place(project_id):
    data = request.get_json(silent=True) or {}

    external_id = str(data.get("external_id", "")).strip()
    if not external_id:
        return jsonify({"error": "external_id is required."}), 422

    conn = get_db()
    try:
        project, err = _project_or_404(conn, project_id)
        if err:
            return err

        count = conn.execute(
            "SELECT COUNT(*) as cnt FROM project_places WHERE project_id = ?",
            (project_id,),
        ).fetchone()["cnt"]

        if count >= MAX_PLACES:
            return jsonify(
                {"error": f"Project already has {MAX_PLACES} places (maximum reached)."}
            ), 409

        exists = conn.execute(
            "SELECT id FROM project_places WHERE project_id = ? AND external_id = ?",
            (project_id, external_id),
        ).fetchone()

        if exists:
            return jsonify(
                {"error": "This place is already in the project."}
            ), 409

        try:
            artwork = fetch_artwork(external_id)
        except ArtInstituteError as exc:
            return jsonify({"error": str(exc)}), 422

        notes = data.get("notes")

        cursor = conn.execute(
            """INSERT INTO project_places
                   (project_id, external_id, title, artist, image_url, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                artwork["external_id"],
                artwork["title"],
                artwork.get("artist"),
                artwork.get("image_url"),
                notes,
            ),
        )
        place_id = cursor.lastrowid
        conn.commit()

        place = row_to_dict(
            conn.execute(
                "SELECT * FROM project_places WHERE id = ?", (place_id,)
            ).fetchone()
        )
    finally:
        conn.close()

    return jsonify(place), 201

@places_bp.route("/projects/<int:project_id>/places", methods=["GET"])
def list_places(project_id):
    conn = get_db()
    try:
        _, err = _project_or_404(conn, project_id)
        if err:
            return err

        places = rows_to_list(
            conn.execute(
                "SELECT * FROM project_places WHERE project_id = ? ORDER BY created_at",
                (project_id,),
            ).fetchall()
        )
    finally:
        conn.close()

    return jsonify({"places": places, "total": len(places)}), 200

@places_bp.route("/projects/<int:project_id>/places/<int:place_id>", methods=["GET"])
def get_place(project_id, place_id):
    conn = get_db()
    try:
        _, err = _project_or_404(conn, project_id)
        if err:
            return err

        place, err = _place_or_404(conn, project_id, place_id)
        if err:
            return err
    finally:
        conn.close()

    return jsonify(place), 200


@places_bp.route("/projects/<int:project_id>/places/<int:place_id>", methods=["PUT"])
def update_place(project_id, place_id):
    data = request.get_json(silent=True) or {}

    conn = get_db()
    try:
        _, err = _project_or_404(conn, project_id)
        if err:
            return err

        place, err = _place_or_404(conn, project_id, place_id)
        if err:
            return err

        notes = data.get("notes", place["notes"])

        conn.execute(
            """UPDATE project_places
               SET notes = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (notes, place_id),
        )
        conn.commit()

        place = row_to_dict(
            conn.execute(
                "SELECT * FROM project_places WHERE id = ?", (place_id,)
            ).fetchone()
        )
    finally:
        conn.close()

    return jsonify(place), 200


@places_bp.route(
    "/projects/<int:project_id>/places/<int:place_id>/visit", methods=["PATCH"]
)
def mark_visited(project_id, place_id):
    conn = get_db()
    try:
        _, err = _project_or_404(conn, project_id)
        if err:
            return err

        place, err = _place_or_404(conn, project_id, place_id)
        if err:
            return err

        if place["is_visited"]:
            return jsonify({"error": "Place is already marked as visited."}), 409

        conn.execute(
            """UPDATE project_places
               SET is_visited = 1, updated_at = datetime('now')
               WHERE id = ?""",
            (place_id,),
        )

        _sync_completion(conn, project_id)
        conn.commit()

        place = row_to_dict(
            conn.execute(
                "SELECT * FROM project_places WHERE id = ?", (place_id,)
            ).fetchone()
        )
        project = row_to_dict(
            conn.execute(
                "SELECT id, name, is_completed FROM travel_projects WHERE id = ?",
                (project_id,),
            ).fetchone()
        )
    finally:
        conn.close()

    return jsonify(
        {
            "place": place,
            "project_completed": bool(project["is_completed"]),
        }
    ), 200