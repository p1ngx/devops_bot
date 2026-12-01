FROM postgres:latest
ENV POSTGRES_DB='contacts'
COPY init.sql /docker-entrypoint-initdb.d/00_init.sql
EXPOSE 5432

