FROM node:20-alpine

WORKDIR /app/web

COPY web/package.json web/package-lock.json ./
RUN npm ci

COPY web /app/web

EXPOSE 3001

CMD ["npm", "run", "dev", "--", "--hostname", "0.0.0.0", "--port", "3001"]
