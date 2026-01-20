FROM postgres:17
COPY init.sql /docker-entrypoint-initdb.d/

RUN echo "host replication repl_user 0.0.0.0/0 scram-sha-256" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "wal_level = replica" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "max_wal_senders = 10" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "archive_mode = on" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "archive_command = '/bin/true'" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "logging_collector = on" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "log_directory = '/var/log/postgresql'" >> /usr/share/postgresql/postgresql.conf.sample && \
    echo "log_replication_commands = on" >> /usr/share/postgresql/postgresql.conf.sample