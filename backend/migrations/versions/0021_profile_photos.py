"""Students can use a photo of their own as their picture.

It is seen by the student, by classmates on the same leaderboard after both joined, and by
administrators, who can remove it. It is deleted with the private study data of a student who left."""
from alembic import op

revision = "0021"
down_revision = "0020"


def replaced(function, *changes):
    """Changes the text of a function that exists, and stops if a part is not there."""
    steps = "".join(f"""
                IF strpos(body, $x${old}$x$) = 0 THEN RAISE EXCEPTION 'Nothing to replace'; END IF;
                body := replace(body, $x${old}$x$, $x${new}$x$);""" for old, new in changes)
    return f"""
        DO $do$ DECLARE body text := pg_get_functiondef('app.{function}'::regprocedure);
        BEGIN {steps}
            DROP FUNCTION app.{function};
            EXECUTE body;
            REVOKE ALL ON FUNCTION app.{function} FROM PUBLIC;
            GRANT EXECUTE ON FUNCTION app.{function} TO app_backend;
        END $do$"""


def upgrade():
    # A new photo gets a new ID, so an old one is never shown in its place
    op.execute("""
        CREATE TABLE app.profile_photos (
            student_id bigint PRIMARY KEY,
            institution_id bigint NOT NULL,
            id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
            picture bytea NOT NULL CHECK (octet_length(picture) BETWEEN 1 AND 102400),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (institution_id, student_id)
                REFERENCES app.student_profiles (institution_id, user_id)
        )""")
    op.execute("ALTER TABLE app.profile_photos ENABLE ROW LEVEL SECURITY")
    op.execute("GRANT SELECT, INSERT, DELETE ON app.profile_photos TO app_backend")
    op.execute("""CREATE POLICY own ON app.profile_photos FOR ALL TO app_backend
        USING (student_id = (SELECT app.me()))
        WITH CHECK (student_id = (SELECT app.me()) AND (SELECT app.my_role()) = 'student')""")
    for action in ("SELECT", "DELETE"):
        op.execute(f"""CREATE POLICY admin_{action.lower()} ON app.profile_photos FOR {action}
            TO app_backend USING ((SELECT app.my_role()) = 'admin'
                                  AND institution_id = (SELECT app.my_institution()))""")
    op.execute("""
        CREATE FUNCTION app.profile_photo(photo uuid) RETURNS bytea
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
            SELECT f.picture FROM app.profile_photos f WHERE f.id = photo AND (
                f.student_id = app.me()
                OR (app.my_role() = 'admin' AND f.institution_id = app.my_institution())
                OR EXISTS (
                    SELECT 1 FROM app.enrolments mine
                    JOIN app.enrolments e ON e.course_id = mine.course_id
                    JOIN app.users u ON u.id = e.student_id AND u.active
                    JOIN app.student_profiles my ON my.user_id = mine.student_id AND my.leaderboard
                    JOIN app.student_profiles p ON p.user_id = e.student_id AND p.leaderboard
                    WHERE mine.student_id = app.me() AND e.student_id = f.student_id))
        $$""")
    op.execute("REVOKE ALL ON FUNCTION app.profile_photo(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.profile_photo(uuid) TO app_backend")
    op.execute(replaced(
        "leaderboards()", ("avatar text, place bigint", "avatar text, photo uuid, place bigint"),
        ("r.name, r.avatar,", "r.name, r.avatar, "
         "(SELECT f.id FROM app.profile_photos f WHERE f.student_id = r.id),")))
    op.execute(replaced(
        "erase_private_study(bigint)", ("UPDATE app.users SET erased_at",
         "DELETE FROM app.profile_photos WHERE student_id = student;\n"
         "            UPDATE app.users SET erased_at")))


def downgrade():
    raise RuntimeError("Restore a backup instead of going back.")
