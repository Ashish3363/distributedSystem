FROM postgres:19

# Patroni runs inside its own virtualenv so it does not touch system Python.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv curl \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/patroni \
    && /opt/patroni/bin/pip install --no-cache-dir "patroni[etcd3,psycopg3]==5.0.0"

ENV PATH="/opt/patroni/bin:${PATH}"

# Data directory parent. A new named volume copies this ownership.
RUN mkdir -p /var/lib/postgresql/data \
    && chown -R postgres:postgres /var/lib/postgresql \
    && chmod 700 /var/lib/postgresql/data

COPY --chown=postgres:postgres patroni.yml /etc/patroni/patroni.yml
COPY --chown=postgres:postgres --chmod=755 post_bootstrap.sh /etc/patroni/post_bootstrap.sh

USER postgres
EXPOSE 5432 8008

# Replace the official postgres entrypoint: Patroni starts and manages PostgreSQL.
ENTRYPOINT ["patroni", "/etc/patroni/patroni.yml"]
