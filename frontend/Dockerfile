# ---- build the static bundle ---------------------------------------------------
FROM node:20-alpine AS build
WORKDIR /app
ARG VITE_SOURCE_URL
ENV VITE_SOURCE_URL=${VITE_SOURCE_URL}
COPY package.json package-lock.json* ./
# npm ci when a lockfile is committed, otherwise resolve from package.json
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY . .
RUN npm run build

# ---- serve with nginx (also proxies /api to the backend) -----------------------
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --retries=6 CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
