FROM postgres:17-bookworm@sha256:665dc7b37ac52a17e298511414c21d23ffa4e6a6ef6225b3e5d59c7afb35e994 AS pgvector-build

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates build-essential git postgresql-server-dev-17 \
    && rm -rf /var/lib/apt/lists/*

RUN git init /tmp/pgvector \
    && git -C /tmp/pgvector remote add origin https://github.com/pgvector/pgvector.git \
    && git -C /tmp/pgvector fetch --depth=1 origin f37c13f68b57d2c3472b2214fbcff699d6d34876 \
    && git -C /tmp/pgvector checkout --detach FETCH_HEAD \
    && make -C /tmp/pgvector \
    && make -C /tmp/pgvector install

FROM postgres:17-bookworm@sha256:665dc7b37ac52a17e298511414c21d23ffa4e6a6ef6225b3e5d59c7afb35e994
COPY --from=pgvector-build /usr/lib/postgresql/17/lib/vector.so /usr/lib/postgresql/17/lib/vector.so
COPY --from=pgvector-build /usr/share/postgresql/17/extension/vector* /usr/share/postgresql/17/extension/
COPY --chmod=0555 init-app.sh /docker-entrypoint-initdb.d/10-shanaya.sh
