# Stage 1: Build the React + Vite frontend
FROM node:20-alpine AS builder
WORKDIR /app

# Pass the deployed backend API URL at build time, e.g. https://hirewise-api-xxx.run.app/api
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

COPY package*.json ./
RUN npm ci || npm install

COPY . .
RUN npm run build

# Stage 2: Serve static files cleanly with Nginx on Cloud Run port 8080
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
