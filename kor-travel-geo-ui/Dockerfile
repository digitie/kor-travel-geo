FROM --platform=$BUILDPLATFORM node:26.13.1-trixie-slim@sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5 AS deps
RUN npm install --global npm@12.0.1

WORKDIR /app
COPY package.json package-lock.json .npmrc ./
COPY vendor ./vendor
RUN --mount=type=cache,id=kor-travel-web-npm-v2,target=/root/.npm,sharing=locked \
    npm ci --engine-strict --prefer-offline --no-audit --no-fund

FROM --platform=$BUILDPLATFORM node:26.13.1-trixie-slim@sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5 AS builder
RUN npm install --global npm@12.0.1

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN --mount=type=cache,id=kor-travel-geo-next-v2,target=/app/.next/cache,sharing=locked \
    npm run build
# 이 앱은 tracked public/이 없으므로 runtime static 디렉터리를 명시한다.
RUN mkdir -p /app/public

FROM node:26.13.1-trixie-slim@sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5 AS runner
# 운영 Compose healthcheck가 점검마다 node interpreter를 띄우지 않고 curl로 HTTP 2xx를 확인한다.
COPY docker/install-healthcheck-curl.sh /tmp/install-healthcheck-curl.sh
RUN sh /tmp/install-healthcheck-curl.sh && rm /tmp/install-healthcheck-curl.sh

WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV HOSTNAME=0.0.0.0
ENV PORT=12505
ENV HOME=/home/node \
    XDG_CACHE_HOME=/home/node/.cache

# 실행에 쓰는 파일만 담는다. CPU별 파일(sharp 등)은 빠지므로 빌드한 CPU와 달라도 된다.
COPY --from=builder --chown=node:node /app/.next/standalone ./
# standalone에는 public과 정적 파일이 없다. MapLibre worker는 정적 파일에 들어 있다.
COPY --from=builder /app/public ./public
COPY --from=builder --chown=node:node /app/.next/static ./.next/static
# 권한 조정은 새 이미지의 생성 산출물/cache에만 적용한다.
RUN mkdir -p /app/.next/cache /home/node/.cache \
    && chown node:node /app/.next/cache /home/node/.cache
USER node

EXPOSE 12505
CMD ["node", "server.js"]
