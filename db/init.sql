CREATE TABLE emails (
    id SERIAL PRIMARY KEY,
    email VARCHAR(100) NOT NULL
);

CREATE TABLE phones (
    id SERIAL PRIMARY KEY,
    phone VARCHAR(20) NOT NULL
);

INSERT INTO emails (email)
VALUES
    ('test@test.com'),
    ('mihname13@gmail.com');

INSERT INTO phones (phone)
VALUES
    ('+7(999) 555-62-84'),
    ('+7(999) 999-99-99');

CREATE USER repl_user WITH REPLICATION ENCRYPTED PASSWORD '123';
SELECT pg_create_physical_replication_slot('replication_slot');


