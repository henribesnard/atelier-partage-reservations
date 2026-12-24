-- Migration 0001 : schéma initial (session 02).
-- Ne jamais modifier ce fichier une fois livré : tout changement de schéma
-- passe par une nouvelle migration numérotée (0002_..., 0003_...).
-- Le moteur de migration (app/db/__init__.py) ouvre la transaction et fixe
-- PRAGMA user_version : ce script ne contient ni BEGIN, ni COMMIT.
--
-- Instants : texte ISO 8601 UTC au format fixe AAAA-MM-JJTHH:MM:SSZ, pour que
-- la comparaison de chaînes suive l'ordre chronologique.

CREATE TABLE user (
    id INTEGER PRIMARY KEY,
    login TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('membre', 'administrateur')),
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE user_session (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES user (id) ON DELETE RESTRICT,
    token_hash TEXT NOT NULL UNIQUE,
    csrf_token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE INDEX user_session_user_id ON user_session (user_id);

CREATE TABLE resource (
    id INTEGER PRIMARY KEY,
    type TEXT NOT NULL CHECK (type IN ('salle', 'equipement')),
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    capacity INTEGER CHECK (capacity IS NULL OR capacity >= 1),
    usage_info TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archivee')),
    created_at TEXT NOT NULL,
    archived_at TEXT,
    CHECK (
        (status = 'active' AND archived_at IS NULL)
        OR (status = 'archivee' AND archived_at IS NOT NULL)
    )
);

CREATE TABLE booking (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES user (id) ON DELETE RESTRICT,
    start_utc TEXT NOT NULL CHECK (
        start_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
    ),
    end_utc TEXT NOT NULL CHECK (
        end_utc GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
    ),
    status TEXT NOT NULL DEFAULT 'confirmee' CHECK (status IN ('confirmee', 'annulee')),
    note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    cancelled_at TEXT,
    cancelled_by INTEGER REFERENCES user (id) ON DELETE RESTRICT,
    CHECK (end_utc > start_utc),
    CHECK (
        (status = 'confirmee' AND cancelled_at IS NULL AND cancelled_by IS NULL)
        OR (status = 'annulee' AND cancelled_at IS NOT NULL AND cancelled_by IS NOT NULL)
    )
);

CREATE INDEX booking_user_id ON booking (user_id);
CREATE INDEX booking_start_utc ON booking (start_utc);

CREATE TABLE booking_resource (
    booking_id INTEGER NOT NULL REFERENCES booking (id) ON DELETE RESTRICT,
    resource_id INTEGER NOT NULL REFERENCES resource (id) ON DELETE RESTRICT,
    PRIMARY KEY (booking_id, resource_id)
);

CREATE INDEX booking_resource_resource_id ON booking_resource (resource_id, booking_id);

-- Anti-chevauchement [début, fin) : une liaison vers une réservation
-- confirmée est refusée si la même ressource est déjà liée à une autre
-- réservation confirmée dont l'intervalle chevauche le sien. Les réservations
-- annulées sont ignorées des deux côtés. Erreur : sqlite3.IntegrityError
-- avec le message 'booking_overlap'.
CREATE TRIGGER booking_resource_no_overlap
BEFORE INSERT ON booking_resource
FOR EACH ROW
WHEN (SELECT status FROM booking WHERE id = NEW.booking_id) = 'confirmee'
BEGIN
    SELECT RAISE(ABORT, 'booking_overlap')
    WHERE EXISTS (
        SELECT 1
        FROM booking_resource AS other_link
        JOIN booking AS other ON other.id = other_link.booking_id
        JOIN booking AS candidate ON candidate.id = NEW.booking_id
        WHERE other_link.resource_id = NEW.resource_id
          AND other.id <> NEW.booking_id
          AND other.status = 'confirmee'
          AND other.start_utc < candidate.end_utc
          AND candidate.start_utc < other.end_utc
    );
END;
