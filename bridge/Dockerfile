FROM node:22-slim
RUN npm install -g kirograph@1.6.4 && npm cache clean --force
COPY server.mjs /srv/server.mjs
# The image's `node` user is uid 1000, the same as the app, so both can write the shared volume.
RUN mkdir -p /workspace && chown node:node /workspace
USER node
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s CMD node -e "fetch('http://127.0.0.1:7070/healthz').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
CMD ["node", "/srv/server.mjs"]
