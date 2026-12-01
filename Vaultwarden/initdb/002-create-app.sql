-- Fresh database only, after the official Guacamole 001-initdb.sql.
-- Read the mounted application secret as the bootstrap superuser, not via argv.
DO $$
BEGIN
    EXECUTE format(
        'CREATE ROLE guacamole_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L',
        pg_read_file('/run/secrets/guac_postgres_password')
    );
END;
$$;

GRANT CONNECT ON DATABASE guacamole_db TO guacamole_user;
GRANT USAGE ON SCHEMA public TO guacamole_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO guacamole_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO guacamole_user;
