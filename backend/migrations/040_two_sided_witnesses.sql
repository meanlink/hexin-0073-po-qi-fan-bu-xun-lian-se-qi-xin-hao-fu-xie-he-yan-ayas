ALTER TABLE users DROP CONSTRAINT users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN ('admin', 'operator', 'viewer', 'teacher'));

ALTER TABLE visible_panels ADD COLUMN layer text NOT NULL DEFAULT 'front';
ALTER TABLE visible_panels ADD CONSTRAINT visible_panels_layer_check CHECK (layer IN ('front', 'back'));

ALTER TABLE presentation_turns ADD COLUMN sealed_at timestamptz;

ALTER TABLE cue_readings DROP COLUMN inferred_cue;
ALTER TABLE cue_readings DROP COLUMN cue_probability;
ALTER TABLE cue_readings DROP COLUMN "overlaps";

CREATE TABLE side_readings (
    turn_id bigint NOT NULL REFERENCES cue_readings(turn_id),
    side text NOT NULL CHECK (side IN ('front', 'back')),
    read_flags jsonb NOT NULL,
    hidden_flags jsonb NOT NULL,
    inferred_cue text NOT NULL CHECK (inferred_cue IN ('entry','pause','circle')),
    cue_probability numeric(8,7) NOT NULL CHECK (cue_probability BETWEEN 0 AND 1),
    passed boolean NOT NULL,
    PRIMARY KEY (turn_id, side)
);

CREATE TABLE side_witnesses (
    turn_id bigint NOT NULL REFERENCES presentation_turns(id),
    side text NOT NULL CHECK (side IN ('front', 'back')),
    teacher text NOT NULL REFERENCES users(username),
    read_flags jsonb NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now(),
    carried_from bigint REFERENCES presentation_turns(id),
    PRIMARY KEY (turn_id, side),
    UNIQUE (turn_id, teacher)
);

INSERT INTO side_witnesses (turn_id, side, teacher, read_flags)
SELECT turn_id, 'front', teacher, read_flags FROM witnessed_views;
DROP TABLE witnessed_views;
