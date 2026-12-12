#!/bin/sh
# 운영 Compose healthcheck가 점검마다 node interpreter를 띄우지 않고 curl로 HTTP 2xx를 확인한다.
# Common frontend guard는 Node Dockerfile RUN에 정적 script만 허용하므로 apk 설치를 여기 둔다.
set -eu
apk add --no-cache curl
curl --version >/dev/null
