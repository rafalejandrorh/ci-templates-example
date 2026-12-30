FROM php:8.3-fpm-alpine AS build
RUN apk add --no-cache git unzip icu-dev libzip-dev postgresql-dev \
    && docker-php-ext-install intl zip opcache pdo_pgsql
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-interaction --prefer-dist
COPY . .
RUN composer dump-autoload -o --no-dev \
    && php bin/console cache:warmup --env=prod

FROM php:8.3-fpm-alpine
RUN apk add --no-cache icu-libs libzip postgresql-libs \
    && docker-php-ext-install intl zip opcache pdo_pgsql
WORKDIR /app
COPY --from=build /app /app
USER www-data
