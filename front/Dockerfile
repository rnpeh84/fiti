# 1. 빌드 단계
FROM node:24-alpine AS builder
WORKDIR /app

# 종속성 설치
COPY package.json package-lock.json ./
RUN npm ci

# 소스 복사 및 빌드
COPY . .
RUN npm run build

# 2. 실행 단계
FROM node:24-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
# 보안을 위해 비루트 사용자 권한 사용 권장 (선택 사항)

# 빌드 결과물 복사
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json

EXPOSE 3000
CMD ["npm", "start"]
