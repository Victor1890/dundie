FROM node:22-slim AS build
RUN npm install -g pnpm@11.1.2
WORKDIR /src
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
# "/" is the page's own address: Caddy passes /ws on to the backend.
RUN DD_BACKEND_URL=/ pnpm build

FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist/client /srv
