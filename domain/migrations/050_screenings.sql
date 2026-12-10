CREATE TABLE screenings_revisions (
    ref TEXT NOT NULL CHECK(length(ref) BETWEEN 1 AND 80),
    revision INTEGER NOT NULL CHECK(revision > 0),
    withdrawn INTEGER NOT NULL DEFAULT 0 CHECK(withdrawn IN (0,1)),
    source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
    prior INTEGER,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    package_key TEXT NOT NULL CHECK(length(package_key) BETWEEN 1 AND 400),
start TEXT NOT NULL CHECK(length(start) BETWEEN 1 AND 400),
seats INTEGER NOT NULL CHECK (seats BETWEEN 1 AND 500),
rank INTEGER NOT NULL,
score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
packages_ref TEXT NOT NULL,
packages_revision INTEGER NOT NULL,
    PRIMARY KEY (ref, revision),
    CHECK (prior IS NULL OR prior = revision - 1),
    FOREIGN KEY (ref, prior) REFERENCES screenings_revisions (ref, revision),
FOREIGN KEY (packages_ref,packages_revision) REFERENCES packages_revisions (ref, revision)
);
CREATE INDEX screenings_unwithdrawn_reference ON screenings_revisions (ref, revision DESC)
    WHERE withdrawn=0;
CREATE INDEX screenings_by_timestamp ON screenings_revisions (recorded_at, ref, revision);
CREATE VIEW screenings_current AS
    SELECT r.* FROM screenings_revisions AS r
    WHERE r.revision = (
        SELECT MAX(v.revision) FROM screenings_revisions AS v WHERE v.ref=r.ref
    );
