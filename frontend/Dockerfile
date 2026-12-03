# --- Builder: compila los assets estáticos con Vite ---
FROM node:18-alpine AS builder

WORKDIR /app

# Instalar dependencias primero para aprovechar la caché de capas de Docker.
COPY package*.json ./
RUN npm ci

# Vite hornea estas variables en el bundle en tiempo de build.
ARG VITE_API_URL
ARG VITE_ALUMNO_INVITE_TOKEN
ARG VITE_PROFESOR_INVITE_TOKEN
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_ALUMNO_INVITE_TOKEN=$VITE_ALUMNO_INVITE_TOKEN
ENV VITE_PROFESOR_INVITE_TOKEN=$VITE_PROFESOR_INVITE_TOKEN

COPY . .
RUN npm run build

# --- Runtime: sirve los assets con nginx en el MISMO puerto 3000 ---
FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 3000
