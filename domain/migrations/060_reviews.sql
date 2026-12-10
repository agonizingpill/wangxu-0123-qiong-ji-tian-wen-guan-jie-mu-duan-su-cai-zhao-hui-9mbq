CREATE TABLE review_revisions (
    ref TEXT NOT NULL CHECK(length(ref) BETWEEN 1 AND 80),
    revision INTEGER NOT NULL CHECK(revision > 0),
    withdrawn INTEGER NOT NULL DEFAULT 0 CHECK(withdrawn IN (0,1)),
    source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
    prior INTEGER,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    words TEXT NOT NULL CHECK(length(words) BETWEEN 1 AND 400),
    showing TEXT NOT NULL CHECK(length(showing) BETWEEN 1 AND 40),
    layout TEXT NOT NULL CHECK(layout IN ('same', 'split')),
    seats TEXT NOT NULL CHECK(length(seats) BETWEEN 2 AND 4000),
    PRIMARY KEY (ref, revision),
    CHECK (prior IS NULL OR prior = revision - 1),
    FOREIGN KEY (ref, prior) REFERENCES review_revisions (ref, revision)
);
CREATE INDEX review_unwithdrawn_reference ON review_revisions (ref, revision DESC)
    WHERE withdrawn=0;
CREATE INDEX review_by_timestamp ON review_revisions (recorded_at, ref, revision);
CREATE VIEW review_current AS
    SELECT r.* FROM review_revisions AS r
    WHERE r.revision = (
        SELECT MAX(v.revision) FROM review_revisions AS v WHERE v.ref=r.ref
    );
CREATE TABLE review_opinions (
    ref TEXT NOT NULL CHECK(length(ref) BETWEEN 1 AND 80),
    seat TEXT NOT NULL CHECK(length(seat) BETWEEN 1 AND 20),
    revision INTEGER NOT NULL,
    episode TEXT NOT NULL CHECK(episode IN ('east', 'west')),
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 400),
    package_key TEXT NOT NULL CHECK(length(package_key) BETWEEN 1 AND 80),
    screening TEXT NOT NULL CHECK(length(screening) BETWEEN 1 AND 80),
    extension TEXT,
    opinion TEXT NOT NULL CHECK(length(opinion) BETWEEN 1 AND 400),
    source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (ref, seat),
    FOREIGN KEY (ref, revision) REFERENCES review_revisions (ref, revision)
);
CREATE INDEX review_opinions_by_reference ON review_opinions (ref, revision);
