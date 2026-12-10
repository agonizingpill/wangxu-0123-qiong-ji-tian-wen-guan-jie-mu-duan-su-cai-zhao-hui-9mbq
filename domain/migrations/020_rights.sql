CREATE TABLE rights_revisions (
    ref TEXT NOT NULL CHECK(length(ref) BETWEEN 1 AND 80),
    revision INTEGER NOT NULL CHECK(revision > 0),
    withdrawn INTEGER NOT NULL DEFAULT 0 CHECK(withdrawn IN (0,1)),
    source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
    prior INTEGER,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    program_key TEXT NOT NULL CHECK(length(program_key) BETWEEN 1 AND 400),
holder TEXT NOT NULL CHECK(length(holder) BETWEEN 1 AND 400),
expires TEXT NOT NULL CHECK(length(expires) BETWEEN 1 AND 400),
valid INTEGER NOT NULL CHECK (valid IN (0,1)),
rank INTEGER NOT NULL,
score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
programs_ref TEXT NOT NULL,
programs_revision INTEGER NOT NULL,
    PRIMARY KEY (ref, revision),
    CHECK (prior IS NULL OR prior = revision - 1),
    FOREIGN KEY (ref, prior) REFERENCES rights_revisions (ref, revision),
FOREIGN KEY (programs_ref,programs_revision) REFERENCES programs_revisions (ref, revision)
);
CREATE INDEX rights_unwithdrawn_reference ON rights_revisions (ref, revision DESC)
    WHERE withdrawn=0;
CREATE INDEX rights_by_timestamp ON rights_revisions (recorded_at, ref, revision);
CREATE VIEW rights_current AS
    SELECT r.* FROM rights_revisions AS r
    WHERE r.revision = (
        SELECT MAX(v.revision) FROM rights_revisions AS v WHERE v.ref=r.ref
    );
