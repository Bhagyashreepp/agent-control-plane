FROM node:22-alpine AS builder
WORKDIR /app
COPY web/package.json ./
RUN npm install
COPY web ./
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
COPY --chown=node:node --from=builder /app/.next/standalone ./
COPY --chown=node:node --from=builder /app/.next/static ./.next/static
USER node
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD ["wget", "--quiet", "--tries=1", "--spider", "http://127.0.0.1:3000/api/health"]
CMD ["node", "server.js"]
