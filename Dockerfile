FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY dashboard/web/package*.json ./
RUN npm ci
COPY dashboard/web ./
RUN npm run build

FROM golang:1.25-bookworm AS api
WORKDIR /src
COPY dashboard/go.* ./
RUN go mod download
COPY dashboard/*.go ./
RUN CGO_ENABLED=1 go build -trimpath -o /server .

FROM grafana/k6:1.3.0 AS load
FROM python:3.12-slim-bookworm
WORKDIR /app
COPY dashboard/requirements.txt dashboard/
ENV TF_CHROME=/usr/bin/chromium PYTHONDONTWRITEBYTECODE=1 TF_SQLITE=/data/testforge.db
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 chromium && pip install --no-cache-dir -r dashboard/requirements.txt && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 forge && mkdir /data && chown forge /data
COPY --from=api /server /usr/local/bin/forge
COPY --from=load /usr/bin/k6 /usr/local/bin/k6
COPY --from=web /web/dist dashboard/web/dist
COPY dashboard/templates.json dashboard/load.js dashboard/
COPY dashboard/integrations.py dashboard/smoke.py dashboard/
COPY forge.py ./
COPY platforms platforms
COPY frameworks frameworks
COPY tools tools
USER 10001
EXPOSE 8716
ENTRYPOINT ["forge","-addr","0.0.0.0:8716"]
CMD ["-demo"]
