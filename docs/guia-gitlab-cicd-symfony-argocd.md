---
title: "CI/CD con GitLab self-hosted"
subtitle: "Guía paso a paso: Symfony, runners Docker, SonarQube, Kubernetes, Helm y Argo CD"
author: "Runbook de implementación"
date: "28 de diciembre de 2026"
lang: es
---

# 1. Portada, alcance y placeholders

Esta guía explica **qué compone GitLab CI/CD** y **cómo implementarlo** en una instancia **self-hosted** para un backend **Symfony** que corre en **Kubernetes**. GitLab construye, prueba y publica la imagen. **Argo CD** despliega el chart **Helm** leyendo Git.

El documento es autocontenido. Sustituye siempre los placeholders por tus valores reales.

| Placeholder | Significado |
| --- | --- |
| `https://gitlab.ejemplo.tld` | URL de tu GitLab |
| `https://sonarqube.ejemplo.tld` | URL de SonarQube (TLS) |
| `https://argocd.ejemplo.tld` | URL de Argo CD |
| `registry.gitlab.ejemplo.tld` | Container Registry de GitLab |
| `10.0.0.10` | IP de la VM de GitLab |
| `10.0.0.20` | IP de la VM de SonarQube |
| `10.0.0.30` | IP de la VM del runner |
| `grupo/app-symfony` | Repo de la aplicación (código + Dockerfile) |
| `infra/gitops` | Repo GitOps (chart Helm + Applications de Argo CD) |
| `infra/sonarqube-gitlab` | Path del repo de plantillas CI |
| `grupo_app` | `sonar.projectKey` de la aplicación |
| `app-symfony` | Nombre del chart, release e imagen |

## Qué entra

- Conceptos y piezas de GitLab CI/CD (pipeline, stages, jobs, runners, YAML, variables, artifacts, cache, environments, includes)
- GitLab Runner self-hosted con executor Docker
- Pipeline Symfony: PHP-CS-Fixer, PHPUnit, cobertura Clover
- Build de imagen con Kaniko y push al Container Registry de GitLab
- Integración con SonarQube Community Build
- GitOps: Helm + Argo CD. Staging automático; producción con promoción manual
- Protecciones de rama, *Pipelines must succeed* y entornos protegidos

## Qué no entra

- Instalación de GitLab Server
- Instalación completa de SonarQube: usa la guía `guia-sonarqube-gitlab` / `sonarqube-gitlab-community`
- Instalación del clúster Kubernetes ni de Argo CD (se asumen ya operativos)
- GitLab Agent for Kubernetes, Auto DevOps, `helm upgrade` desde el runner
- Decoración de merge requests de SonarQube (Developer Edition)

# 2. Qué es CI/CD y cómo fluye en GitLab

**CI (integración continua)** construye y prueba cada cambio. **CD** entrega ese cambio al entorno.

Con Argo CD el reparto es:

- **GitLab CI** = integración continua + publicación del artefacto (imagen) + commit del nuevo tag en el repo GitOps
- **Argo CD** = despliegue continuo hacia Kubernetes, reconciliando el clúster con Git

El flujo de esta guía es **entrega continua**: staging se actualiza solo cuando `main` está verde; producción espera un job manual que escribe el tag en Git. Argo aplica ese Git al clúster.

GitLab CI/CD vive en el mismo GitLab que el código. El contrato del pipeline es `.gitlab-ci.yml`. El contrato del despliegue es el repo `infra/gitops`.

## 2.1 Flujo de un cambio

1. Un desarrollador hace push o abre un merge request en `grupo/app-symfony`.
2. GitLab lee `.gitlab-ci.yml` y **crea un pipeline**.
3. Un **runner** ejecuta lint, test y, en `main`, SonarQube.
4. Si `main` está verde, Kaniko construye la imagen y la publica en el registry con tag `$CI_COMMIT_SHA`.
5. El job de promoción escribe ese tag en `infra/gitops` (`values-staging.yaml`).
6. Argo CD detecta el commit, renderiza Helm y actualiza el Deployment en el namespace de staging.
7. Producción: un Maintainer lanza el job manual; el mismo mecanismo escribe `values-production.yaml`; Argo sincroniza producción.

```
Developer --> GitLab (app-symfony)
                 |
                 | pipeline
                 v
           Runner Docker
                 |
     +-----------+-----------+
     |           |           |
   lint        test       sonar
     |           |           |
     +-----------+-----------+
                 |
                 v
           Kaniko --> Registry
                 |
                 v
        commit tag --> infra/gitops
                 |
                 v
              Argo CD
                 |
        +--------+--------+
        v                 v
   Helm staging     Helm production
        |                 |
        v                 v
   Kubernetes         Kubernetes
```

GitLab **no** ejecuta `kubectl apply` ni `helm upgrade`. El runner no necesita kubeconfig.

## 2.2 Qué dispara un pipeline

| Evento | Cuándo ocurre | Uso típico |
| --- | --- | --- |
| Push a una rama | `git push` | CI de la rama |
| Merge request | abrir o actualizar un MR | validar el cambio antes del merge |
| Tag | crear un tag | release |
| Schedule | cron en GitLab | nocturno, dependencias |
| Manual | *Run pipeline* en la UI | reejecutar o pasar variables |
| API / trigger | otro sistema | orquestación |

## 2.3 Dónde se ve en la UI

- **Build → Pipelines / Jobs / Pipeline editor / Artifacts**
- **Operate → Environments:** historial de promociones GitOps
- **Deploy → Container Registry:** imágenes publicadas
- **Settings → CI/CD:** runners, variables, *Pipelines must succeed*
- Argo CD UI: estado Synced / Healthy de cada Application

Hace falta rol **Maintainer** u **Owner** para configurar CI/CD del proyecto.

# 3. Qué compone GitLab CI/CD

## 3.1 Pipeline

Un **pipeline** es una ejecución de CI/CD para un commit. Reintentar un job reejecuta ese job dentro del mismo pipeline. *Retry* del pipeline crea otra ejecución.

## 3.2 Stages

```yaml
stages:
  - lint
  - test
  - sonar
  - build
  - deploy
```

- Los stages corren **en secuencia**.
- Los jobs del **mismo** stage corren **en paralelo**.
- Si un job del stage falla, el stage siguiente no arranca.
- Un job sin `stage:` cae en `test`.

## 3.3 Jobs

Un **job** tiene nombre único, `script` (o `trigger`) y, casi siempre, `stage`, `image` y `tags`.

```yaml
phpunit:
  stage: test
  image: php:8.3-cli
  tags:
    - docker
  script:
    - composer install --no-interaction --prefer-dist
    - vendor/bin/phpunit
```

## 3.4 Runners

El **runner** ejecuta los jobs. En self-hosted tú lo instalas. Esta guía usa executor **Docker**. Kaniko construye la imagen **dentro** del job, sin Docker-in-Docker y sin `privileged`.

Tags de esta guía: `docker`, `sonar`.

## 3.5 `.gitlab-ci.yml`

Palabras clave globales: `stages`, `default`, `variables`, `workflow`, `include`, `cache`.

Palabras clave de job: `stage`, `image`, `tags`, `script`, `rules`, `needs`, `artifacts`, `cache`, `environment`, `when`, `resource_group`.

## 3.6 Variables

Pares clave-valor. Orígenes: predefined de GitLab, YAML, UI/API.

- **Protected:** solo ramas o tags protegidos
- **Masked / Hidden:** ocultan el valor
- **File:** la variable contiene la ruta de un archivo temporal (claves SSH)
- **Environment scope:** solo en jobs de `staging` o `production`

Nunca pongas secretos en `.gitlab-ci.yml`.

## 3.7 Artifacts y cache

| | Artifacts | Cache |
| --- | --- | --- |
| Objetivo | Pasar resultados entre jobs | Acelerar jobs siguientes |
| Ejemplo | `coverage/clover.xml` | `vendor/` |
| Fiabilidad | GitLab los guarda | Best effort |

SonarQube necesita el Clover como **artifact**. `vendor/` va en **cache**.

## 3.8 Environments y deployments

Un job con `environment: staging` registra en GitLab que se pidió una promoción. El rollout real lo hace Argo CD cuando ve el commit en `infra/gitops`.

`resource_group: staging` evita dos promociones simultáneas al mismo entorno.

## 3.9 Includes y CI/CD components

```yaml
include:
  - project: "infra/sonarqube-gitlab"
    file: "/ci/sonarqube.yml"
    ref: main
```

Al incluir, GitLab **fusiona** configuraciones. No redefinas `sonarqube-check` salvo para ajustar `needs`.

## 3.10 Rules, needs y workflow

- **`rules`:** el job entra o no en el pipeline
- **`needs`:** arranca en cuanto terminen los jobs listados
- **`workflow:rules`:** decide si GitLab crea el pipeline

Usa `rules`, no `only` / `except`.

## 3.11 Piezas fuera de GitLab CI

| Pieza | Rol |
| --- | --- |
| Container Registry | Guarda la imagen inmutable (`:$CI_COMMIT_SHA`) |
| Helm | Empaqueta Deployment, Service, Ingress, Job de migraciones |
| Repo `infra/gitops` | Fuente de verdad del tag desplegado |
| Argo CD | Compara Git con el clúster y sincroniza |

# 4. Arquitectura self-hosted

| Pieza | Rol |
| --- | --- |
| **VM A** `10.0.0.10` | GitLab + Container Registry |
| **VM B** `10.0.0.20` | SonarQube + PostgreSQL |
| **VM C** `10.0.0.30` | GitLab Runner (Docker) |
| **Clúster Kubernetes** | Namespaces `staging` y `production`; Argo CD en `argocd` |

El runner **no** vive dentro del clúster en este diseño. El clúster solo recibe órdenes de Argo CD.

```
Developer
    |
    v
GitLab (VM A) ----cola----> Runner (VM C)
                               |
                               +--> php-cs-fixer / phpunit
                               +--> sonar-scanner --> SonarQube (VM B)
                               +--> Kaniko --> Registry (VM A)
                               +--> git push tag --> infra/gitops
                                                      |
                                                      v
                                                   Argo CD
                                                      |
                                                      v
                                                 Kubernetes
```

Red:

- DNS: `gitlab.ejemplo.tld`, `registry.gitlab.ejemplo.tld`, `sonarqube.ejemplo.tld`, `argocd.ejemplo.tld`
- El contenedor del job no usa `localhost` para GitLab ni SonarQube
- El clúster debe poder **pull** del registry (Secret `gitlab-registry` en cada namespace)
- Argo CD debe poder **leer** `infra/gitops` (deploy key de solo lectura o token)

Hardware mínimo del runner: 2–4 CPU, 8 GB RAM, 40 GB SSD, Docker Engine, GitLab Runner alineado con GitLab.

Activa el Container Registry en GitLab self-hosted antes del primer build. Sin registry no hay artefacto que Argo pueda desplegar.

# 5. Paso 1 — Runners Docker

Instala el runner en **VM C**. Docker Engine tiene que estar ya instalado. Kaniko no requiere `privileged`.

## 5.1 Docker en el host del runner

```sh
sudo apt-get update
sudo apt-get install -y docker.io
sudo usermod -aG docker "$USER"
```

Cierra sesión y vuelve a entrar. Comprueba `docker version`.

Si un job falla con `Cannot connect to the Docker daemon`:

```sh
sudo usermod -aG docker gitlab-runner
sudo systemctl restart gitlab-runner
```

## 5.2 Instalar GitLab Runner

[https://docs.gitlab.com/runner/install/](https://docs.gitlab.com/runner/install/)

```sh
curl -L "https://packages.gitlab.com/install/repositories/runner/gitlab-runner/script.deb.sh" -o script.deb.sh
less script.deb.sh
sudo bash script.deb.sh
sudo apt-get install -y gitlab-runner
```

Mantén la misma major y minor que tu GitLab.

## 5.3 Crear el runner en GitLab

1. **Admin → CI/CD → Runners** o **Group → Build → Runners**
2. Tags: `docker`, `sonar`
3. Desmarca *Run untagged jobs* si este runner no debe tomar jobs sin tags
4. Copia el token `glrt-...`

## 5.4 Registro no interactivo

```sh
export GITLAB_URL="https://gitlab.ejemplo.tld"
export RUNNER_TOKEN="glrt-..."

sudo gitlab-runner register --non-interactive \
  --url "$GITLAB_URL" \
  --token "$RUNNER_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.20" \
  --docker-pull-policy "if-not-present" \
  --docker-privileged="false" \
  --description "docker-php" \
  --tag-list "docker,sonar"
```

## 5.5 `config.toml`

```toml
concurrent = 2
check_interval = 0
shutdown_timeout = 0

[[runners]]
  name = "docker-php"
  url = "https://gitlab.ejemplo.tld"
  token = "glrt-REPLACE-ME"
  executor = "docker"

  [runners.docker]
    tls_verify = true
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
    pull_policy = ["if-not-present"]
    extra_hosts = [
      "gitlab.ejemplo.tld:10.0.0.10",
      "registry.gitlab.ejemplo.tld:10.0.0.10",
      "sonarqube.ejemplo.tld:10.0.0.20",
    ]
```

Añade también el host del registry si no coincide con el de GitLab. Aplica:

```sh
sudo gitlab-runner restart
sudo gitlab-runner verify
```

## 5.6 Verificar el runner

```yaml
test-runner:
  image: alpine:3.20
  tags: [docker]
  script:
    - echo "runner ok"
```

Pipeline verde = el runner clona y ejecuta.

# 6. Paso 2 — Primer `.gitlab-ci.yml`

En la raíz de `grupo/app-symfony`:

```yaml
stages:
  - build
  - test
  - deploy

build-job:
  stage: build
  image: alpine:3.20
  tags: [docker]
  script:
    - echo "Compilando en $CI_COMMIT_SHORT_SHA"

test-job:
  stage: test
  image: alpine:3.20
  tags: [docker]
  script:
    - echo "Probando la rama $CI_COMMIT_BRANCH"

promote-job:
  stage: deploy
  image: alpine:3.20
  tags: [docker]
  script:
    - echo "Promocion GitOps de ejemplo (aun no escribe en gitops)"
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
```

Commit, push y revisa **Build → Pipelines**. Valida YAML en **Build → Pipeline editor**.

Cuando todos los jobs PHP compartan imagen:

```yaml
default:
  image: php:8.3-cli
  tags:
    - docker
```

# 7. Paso 3 — Pipeline Symfony

El ejemplo usa Symfony 7 sobre PHP 8.3, PHP-CS-Fixer y PHPUnit. Ajusta versiones a tu `composer.json`.

Extensiones habituales en CI: `intl`, `zip`, `opcache`, `pdo_pgsql` (o `pdo_sqlite` si los tests usan SQLite), `pcov` para Clover.

## 7.1 Imagen y `before_script`

```yaml
.php-ci:
  image: php:8.3-cli
  tags:
    - docker
  before_script:
    - apt-get update -qq
    - apt-get install -y -qq git unzip libzip-dev libicu-dev libpq-dev $PHPIZE_DEPS
    - docker-php-ext-install zip intl opcache pdo_pgsql
    - pecl install pcov && docker-php-ext-enable pcov
    - curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer
    - composer --version
```

`.php-ci` empieza por `.`: GitLab no lo ejecuta. Los jobs reales lo reutilizan con `extends`.

Cuando exista una imagen CI interna:

```yaml
.php-ci:
  image: registry.gitlab.ejemplo.tld/ci/php-8.3:1
  tags: [docker]
  before_script:
    - composer --version
```

## 7.2 Dependencias Composer privadas

**Opción A — `CI_JOB_TOKEN`.** En el proyecto de la librería autoriza al proyecto de la app (**Settings → CI/CD → Job token permissions**). En el job:

```sh
composer config --global gitlab-token.gitlab.ejemplo.tld gitlab-ci-token "$CI_JOB_TOKEN"
```

El `composer.json` debe usar URL HTTPS.

**Opción B — deploy key SSH.** Clave Ed25519 solo para CI; pública como Deploy key de lectura en la librería; privada como variable File `COMPOSER_SSH_KEY`. En el job:

```sh
mkdir -p ~/.ssh && chmod 700 ~/.ssh
cp "$COMPOSER_SSH_KEY" ~/.ssh/id_ed25519 && chmod 600 ~/.ssh/id_ed25519
printf '%s\n' "$GITLAB_SSH_KNOWN_HOSTS" > ~/.ssh/known_hosts
```

Si GitLab SSH no está en el puerto 22, declara `Host` y `Port` en `~/.ssh/config`. No uses `StrictHostKeyChecking=no`.

## 7.3 Jobs de lint y test

```yaml
php-cs-fixer:
  extends: .php-ci
  stage: lint
  script:
    - composer install --no-interaction --prefer-dist --no-progress
    - vendor/bin/php-cs-fixer fix --dry-run --diff
  cache:
    key:
      files:
        - composer.lock
    paths:
      - vendor/
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

phpunit:
  extends: .php-ci
  stage: test
  script:
    - composer install --no-interaction --prefer-dist --no-progress
    - mkdir -p coverage
    - vendor/bin/phpunit --coverage-clover coverage/clover.xml --log-junit coverage/junit.xml
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - coverage/clover.xml
    reports:
      junit: coverage/junit.xml
  cache:
    key:
      files:
        - composer.lock
    paths:
      - vendor/
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
```

`php-cs-fixer --dry-run` falla el job si el estilo no cumple; no reescribe archivos.

Para tests, usa `APP_ENV=test` y una base aislada (SQLite o un servicio PostgreSQL del job). Los secretos de staging y producción **no** van en `phpunit.xml.dist`.

## 7.4 Pipeline Symfony mínimo

```yaml
stages:
  - lint
  - test

default:
  tags: [docker]

.php-ci:
  image: php:8.3-cli
  before_script:
    - apt-get update -qq
    - apt-get install -y -qq git unzip libzip-dev libicu-dev libpq-dev $PHPIZE_DEPS
    - docker-php-ext-install zip intl opcache pdo_pgsql
    - pecl install pcov && docker-php-ext-enable pcov
    - curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer
    - composer install --no-interaction --prefer-dist --no-progress
  cache:
    key:
      files: [composer.lock]
    paths: [vendor/]

php-cs-fixer:
  extends: .php-ci
  stage: lint
  script:
    - vendor/bin/php-cs-fixer fix --dry-run --diff

phpunit:
  extends: .php-ci
  stage: test
  script:
    - mkdir -p coverage
    - vendor/bin/phpunit --coverage-clover coverage/clover.xml
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - coverage/clover.xml
```

Descarga `coverage/clover.xml` desde el job `phpunit`. Si el XML está vacío, SonarQube verá cobertura 0 %.

# 8. Paso 4 — Variables CI/CD

## 8.1 Variables de grupo

| Variable | Tipo | Flags | Valor |
| --- | --- | --- | --- |
| `SONAR_HOST_URL` | Variable | Protected | `https://sonarqube.ejemplo.tld` |
| `SONAR_TOKEN` | Variable | Masked, Protected, Hidden | token de análisis |

## 8.2 Variables de proyecto para GitOps

| Variable | Tipo | Flags | Uso |
| --- | --- | --- | --- |
| `COMPOSER_SSH_KEY` | File | según sección 7.2 | Composer privado |
| `GITLAB_SSH_KNOWN_HOSTS` | Variable | | `known_hosts` de GitLab |
| `GITOPS_SSH_KEY` | File | Protected | clave con **escritura** en `infra/gitops` |
| `GITOPS_REPO` | Variable | Protected | `git@gitlab.ejemplo.tld:infra/gitops.git` |

El registry **no** necesita variables extra: GitLab inyecta `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER` y `CI_REGISTRY_PASSWORD` (`CI_JOB_TOKEN`).

`GITOPS_SSH_KEY` es File + Protected: solo `main` promociona. La clave pública va como Deploy key **con escritura** en `infra/gitops`.

## 8.3 Variables predefined útiles

| Variable | Uso |
| --- | --- |
| `CI_COMMIT_SHA` | tag inmutable de la imagen |
| `CI_REGISTRY_IMAGE` | ruta de la imagen del proyecto |
| `CI_JOB_TOKEN` | login al registry y Composer |
| `CI_DEFAULT_BRANCH` | reglas de `main` |

## 8.4 Comprobar variables

```yaml
debug-vars:
  image: alpine:3.20
  tags: [docker]
  script:
    - test -n "$SONAR_HOST_URL"
    - test -n "$CI_REGISTRY"
    - test -f "$GITOPS_SSH_KEY"
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
```

# 9. Paso 5 — Artifacts, cache, rules, needs y workflow

## 9.1 Artifacts de cobertura

```yaml
artifacts:
  when: always
  expire_in: 7 days
  paths:
    - coverage/clover.xml
```

```yaml
sonarqube-check:
  needs:
    - job: phpunit
      artifacts: true
```

## 9.2 Cache de Composer

```yaml
cache:
  key:
    files:
      - composer.lock
  paths:
    - vendor/
```

## 9.3 Rules

```yaml
# Producción: manual, solo en main
rules:
  - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
    when: manual
```

## 9.4 Needs

`build-image` espera `phpunit` y `sonarqube-check`. `promote-staging` espera `build-image`. Si PHPUnit falla, no hay imagen nueva ni commit GitOps.

## 9.5 Workflow

```yaml
workflow:
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS
      when: never
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
    - if: $CI_COMMIT_TAG
    - if: $CI_PIPELINE_SOURCE == "web"
    - if: $CI_PIPELINE_SOURCE == "schedule"
```

# 10. Paso 6 — SonarQube en el pipeline

La instalación de SonarQube está en la guía de SonarQube. Aquí solo entra el tramo CI.

Community Build analiza **solo** la rama por defecto.

## 10.1 `sonar-project.properties`

```properties
sonar.projectKey=grupo_app
sonar.projectName=App Symfony

sonar.sources=src
sonar.tests=tests
sonar.exclusions=vendor/**,var/**,public/bundles/**

sonar.php.coverage.reportPaths=coverage/clover.xml
```

## 10.2 Include y `needs`

```yaml
include:
  - project: "infra/sonarqube-gitlab"
    file: "/ci/sonarqube.yml"
    ref: main

stages:
  - lint
  - test
  - sonar
  - build
  - deploy

sonarqube-check:
  needs:
    - job: phpunit
      artifacts: true
```

Declara `stages` en la app para no perder `lint`, `build` y `deploy` si el include trae otra lista.

## 10.3 Quality Gate y merge

1. El scanner espera el Quality Gate.
2. Si el gate falla, el pipeline falla y **no** se construye imagen ni se promociona.
3. Activa **Pipelines must succeed**.
4. El MR (php-cs-fixer + phpunit) bloquea el merge. El análisis Community corre después, en `main`.

```
MR: lint + phpunit  -->  merge si CI verde
                           |
                           v
main: lint + phpunit + sonar --> build imagen --> promote staging
```

# 11. Paso 7 — Deployment con Argo CD, Helm y Kubernetes

Esta es la pieza que cambia respecto a un deploy por SSH. **El deployment ya no es un script en un servidor.** El estado deseado vive en Git. Argo CD es el único actor que escribe en el clúster.

## 11.1 Qué hace cada sistema

| Sistema | Hace | No hace |
| --- | --- | --- |
| GitLab CI | Test, build, push de imagen, commit del tag en GitOps | `kubectl`, `helm upgrade` |
| Registry | Guarda `app-symfony:$CI_COMMIT_SHA` | Decidir qué tag corre |
| Repo `infra/gitops` | Declara chart + values por entorno | Construir la app |
| Argo CD | Renderiza Helm y aplica al namespace | Correr tests |
| Kubernetes | Ejecuta Pods, Services, Jobs | Leer el repo de la app |

Si el pipeline termina verde y Argo está `Synced` + `Healthy`, el deployment terminó. Si GitLab está verde y Argo está `OutOfSync` o `Degraded`, el código se publicó pero el clúster aún no refleja Git, o el rollout falló.

## 11.2 Repos

**`grupo/app-symfony`** (aplicación):

```
Dockerfile
.gitlab-ci.yml
composer.json
src/
tests/
```

**`infra/gitops`** (despliegue):

```
apps/app-symfony/
  Chart.yaml
  values.yaml
  values-staging.yaml
  values-production.yaml
  templates/
    deployment.yaml
    service.yaml
    ingress.yaml
    migration-job.yaml
argocd/
  app-symfony-staging.yaml
  app-symfony-production.yaml
```

Separar repos evita que el commit del tag dispare otro pipeline de la app. Argo solo necesita leer `infra/gitops`.

## 11.3 Imagen de producción

`Dockerfile` mínimo (php-fpm; en el Pod, un sidecar Nginx sirve `public/`):

```dockerfile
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
```

Ajusta extensiones a tu Symfony. `APP_SECRET`, `DATABASE_URL` y el resto de secretos **no** se hornean en la imagen: llegan como variables desde un Secret de Kubernetes.

El tag de la imagen es siempre `$CI_COMMIT_SHA`. No uses `latest` como tag de despliegue: Argo y Kubernetes cachean tags mutables y el rollback deja de ser evidente.

## 11.4 Chart Helm (esqueleto)

`apps/app-symfony/values.yaml`:

```yaml
replicaCount: 2
image:
  repository: registry.gitlab.ejemplo.tld/grupo/app-symfony
  tag: "replace-me"
  pullPolicy: IfNotPresent
imagePullSecrets:
  - name: gitlab-registry
service:
  port: 80
ingress:
  enabled: true
  host: app.ejemplo.tld
resources:
  requests:
    cpu: 100m
    memory: 256Mi
```

`values-staging.yaml` / `values-production.yaml` solo pisan lo que cambia: `image.tag`, `ingress.host`, réplicas.

`templates/deployment.yaml` (fragmento):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Chart.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Chart.Name }}
  template:
    metadata:
      labels:
        app: {{ .Chart.Name }}
    spec:
      imagePullSecrets:
        {{- toYaml .Values.imagePullSecrets | nindent 8 }}
      containers:
        - name: php
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          envFrom:
            - secretRef:
                name: app-symfony-secrets
          ports:
            - containerPort: 9000
          readinessProbe:
            exec:
              command: ["php", "bin/console", "about"]
            initialDelaySeconds: 5
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          volumeMounts:
            - name: public
              mountPath: /var/www/html/public
      volumes:
        - name: public
          emptyDir: {}
```

El ejemplo del volumen `public` es deliberadamente corto: en un chart real, php-fpm y nginx comparten `public/` (imagen única con ambos procesos, o un init container que copie `public/`). Lo importante para GitOps es que el Deployment lea `image.repository` e `image.tag` desde values.

`templates/migration-job.yaml` — hook de Argo CD **antes** del sync:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: {{ .Chart.Name }}-migrate
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  template:
    spec:
      restartPolicy: Never
      imagePullSecrets:
        - name: gitlab-registry
      containers:
        - name: migrate
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          envFrom:
            - secretRef:
                name: app-symfony-secrets
          command: ["php", "bin/console", "doctrine:migrations:migrate", "--no-interaction"]
```

Si el Job PreSync falla, Argo **no** actualiza el Deployment. El código nuevo no entra a servir contra un esquema a medias.

Crea a mano, fuera de Git, los Secrets `gitlab-registry` y `app-symfony-secrets` en cada namespace. GitOps no es sitio para secretos en claro. Usa Sealed Secrets o External Secrets si quieres declararlos.

## 11.5 Applications de Argo CD

`argocd/app-symfony-staging.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: app-symfony-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://gitlab.ejemplo.tld/infra/gitops.git
    targetRevision: main
    path: apps/app-symfony
    helm:
      valueFiles:
        - values.yaml
        - values-staging.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: staging
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

`argocd/app-symfony-production.yaml` es igual, con `values-production.yaml`, namespace `production` y **sin** `automated` si quieres un segundo candado. En esta guía producción usa sync **manual** en Argo **además** del job manual de GitLab: el Maintainer promociona en GitLab y luego sincroniza (o aprueba) en Argo.

Aplica las Applications una vez:

```sh
kubectl apply -f argocd/app-symfony-staging.yaml
kubectl apply -f argocd/app-symfony-production.yaml
```

Staging queda en auto-sync: cada commit de GitOps se aplica solo. Producción espera sync manual.

## 11.6 Job de build de imagen (Kaniko)

Kaniko corre sin Docker daemon y sin `privileged`. Fija un tag de imagen Kaniko en producción; `debug` incluye shell, necesario para GitLab CI.

```yaml
build-image:
  stage: build
  tags: [docker]
  image:
    name: ghcr.io/osscontainertools/kaniko:debug
    entrypoint: [""]
  needs:
    - job: phpunit
    - job: sonarqube-check
  script:
    - /kaniko/executor
      --context "${CI_PROJECT_DIR}"
      --dockerfile "${CI_PROJECT_DIR}/Dockerfile"
      --destination "${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA}"
      --destination "${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHORT_SHA}"
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
```

GitLab autentica Kaniko contra su registry con las variables predefined. Si el registry usa CA interna, añade el certificado a `/kaniko/ssl/certs/ca-certificates.crt`.

Comprueba en **Deploy → Container Registry** que existe `$CI_COMMIT_SHA`.

## 11.7 Jobs de promoción GitOps

El “deploy” de GitLab es este commit:

```yaml
.promote-gitops:
  stage: deploy
  image: alpine:3.20
  tags: [docker]
  before_script:
    - apk add --no-cache git openssh-client yq
    - mkdir -p ~/.ssh && chmod 700 ~/.ssh
    - cp "$GITOPS_SSH_KEY" ~/.ssh/id_ed25519 && chmod 600 ~/.ssh/id_ed25519
    - printf '%s\n' "$GITLAB_SSH_KNOWN_HOSTS" > ~/.ssh/known_hosts
    - git clone "$GITOPS_REPO" gitops
    - cd gitops
    - git config user.email "ci@gitlab.ejemplo.tld"
    - git config user.name "GitLab CI"

promote-staging:
  extends: .promote-gitops
  resource_group: staging
  environment:
    name: staging
    url: https://staging.app.ejemplo.tld
  needs:
    - job: build-image
  script:
    - yq -i ".image.tag = \"$CI_COMMIT_SHA\"" apps/app-symfony/values-staging.yaml
    - git add apps/app-symfony/values-staging.yaml
    - git diff --cached --quiet && echo "tag ya desplegado" && exit 0
    - git commit -m "staging app-symfony ${CI_COMMIT_SHA}"
    - git push origin HEAD:main
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

promote-production:
  extends: .promote-gitops
  resource_group: production
  environment:
    name: production
    url: https://app.ejemplo.tld
  needs:
    - job: promote-staging
  script:
    - yq -i ".image.tag = \"$CI_COMMIT_SHA\"" apps/app-symfony/values-production.yaml
    - git add apps/app-symfony/values-production.yaml
    - git diff --cached --quiet && echo "tag ya desplegado" && exit 0
    - git commit -m "production app-symfony ${CI_COMMIT_SHA}"
    - git push origin HEAD:main
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
      when: manual
```

Después del push:

1. Argo CD refresca `infra/gitops` (webhook de GitLab o el intervalo de reconciliación, ~3 min por defecto).
2. Staging: auto-sync. Argo ejecuta el Job PreSync de migraciones y luego actualiza el Deployment al nuevo tag.
3. Producción: la Application queda `OutOfSync` hasta que alguien sincroniza en Argo CD (UI o `argocd app sync app-symfony-production`).

Configura un webhook de GitLab hacia Argo CD para no esperar el intervalo.

## 11.8 Comprobar el deployment

En GitLab: job `promote-staging` verde; en `infra/gitops`, `values-staging.yaml` muestra el SHA.

En Argo CD:

```sh
argocd app get app-symfony-staging
```

Esperado: `Synced` y `Healthy`. En el clúster:

```sh
kubectl -n staging get deploy,po
kubectl -n staging get deploy app-symfony -o jsonpath='{.spec.template.spec.containers[0].image}'
```

La imagen debe terminar en `:$CI_COMMIT_SHA`.

```sh
curl -sI https://staging.app.ejemplo.tld | head
```

Producción: el job `promote-production` queda *manual*. Tras ejecutarlo, sincroniza la Application de producción y repite las comprobaciones en el namespace `production`.

## 11.9 Rollback

El rollback GitOps es un commit que restaura el tag anterior:

```sh
git clone git@gitlab.ejemplo.tld:infra/gitops.git
cd gitops
# edita values-staging.yaml: image.tag = <SHA_ANTERIOR>
git commit -am "rollback staging to <SHA_ANTERIOR>"
git push
```

Argo sincroniza y Kubernetes vuelve a ese ReplicaSet. En Argo CD, **History and rollback** revierte a un sync anterior; con auto-sync, desactiva auto-sync un momento o el self-heal puede pelearse con un rollback hecho solo en el clúster.

`kubectl rollout undo` **no** es el camino principal: self-heal devolvería el tag que sigue escrito en Git.

Las migraciones Doctrine hacia adelante pueden impedir un rollback solo de imagen. Ensaya en staging. Si el esquema no es reversible, el rollback incluye restore de base de datos.

# 12. Paso 8 — Protecciones

## 12.1 Rama por defecto protegida

**Settings → Repository → Protected branches:** `main`, merge Maintainers, push No one, force push off.

`SONAR_TOKEN` y `GITOPS_SSH_KEY` son protected: `main` tiene que estarlo.

Protege también `main` de `infra/gitops`. El único escritor automático es la deploy key de CI.

## 12.2 Pipelines must succeed

**Settings → Merge requests → Pipelines must succeed:** on.

## 12.3 Entorno production protegido

**Settings → CI/CD → Protected environments:** `production`, Allowed to deploy: Maintainers.

Así un Developer no pulsa `promote-production`.

## 12.4 Permisos

- Job token: solo los proyectos Composer que la app clona
- Deploy key de Argo sobre `infra/gitops`: **solo lectura**
- Deploy key de CI sobre `infra/gitops`: escritura
- El runner **no** tiene kubeconfig ni rol en el clúster

## 12.5 Secretos fuera de Git

- Secretos Symfony en Kubernetes Secrets (o Sealed/External Secrets)
- `.gitlab-ci.yml` sin tokens ni claves
- Rota `SONAR_TOKEN` y `GITOPS_SSH_KEY` si aparecen en un log

# 13. Pipeline completo de referencia

```yaml
workflow:
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS
      when: never
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
    - if: $CI_COMMIT_TAG
    - if: $CI_PIPELINE_SOURCE == "web"
    - if: $CI_PIPELINE_SOURCE == "schedule"

stages:
  - lint
  - test
  - sonar
  - build
  - deploy

include:
  - project: "infra/sonarqube-gitlab"
    file: "/ci/sonarqube.yml"
    ref: main

default:
  tags: [docker]

.php-ci:
  image: php:8.3-cli
  before_script:
    - apt-get update -qq
    - apt-get install -y -qq git unzip libzip-dev libicu-dev libpq-dev $PHPIZE_DEPS
    - docker-php-ext-install zip intl opcache pdo_pgsql
    - pecl install pcov && docker-php-ext-enable pcov
    - curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer
    - composer install --no-interaction --prefer-dist --no-progress
  cache:
    key:
      files: [composer.lock]
    paths: [vendor/]

php-cs-fixer:
  extends: .php-ci
  stage: lint
  script:
    - vendor/bin/php-cs-fixer fix --dry-run --diff
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

phpunit:
  extends: .php-ci
  stage: test
  script:
    - mkdir -p coverage
    - vendor/bin/phpunit --coverage-clover coverage/clover.xml
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - coverage/clover.xml
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

sonarqube-check:
  needs:
    - job: phpunit
      artifacts: true

build-image:
  stage: build
  image:
    name: ghcr.io/osscontainertools/kaniko:debug
    entrypoint: [""]
  needs:
    - job: phpunit
    - job: sonarqube-check
  script:
    - /kaniko/executor
      --context "${CI_PROJECT_DIR}"
      --dockerfile "${CI_PROJECT_DIR}/Dockerfile"
      --destination "${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA}"
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

.promote-gitops:
  stage: deploy
  image: alpine:3.20
  before_script:
    - apk add --no-cache git openssh-client yq
    - mkdir -p ~/.ssh && chmod 700 ~/.ssh
    - cp "$GITOPS_SSH_KEY" ~/.ssh/id_ed25519 && chmod 600 ~/.ssh/id_ed25519
    - printf '%s\n' "$GITLAB_SSH_KNOWN_HOSTS" > ~/.ssh/known_hosts
    - git clone "$GITOPS_REPO" gitops
    - cd gitops
    - git config user.email "ci@gitlab.ejemplo.tld"
    - git config user.name "GitLab CI"

promote-staging:
  extends: .promote-gitops
  resource_group: staging
  environment:
    name: staging
    url: https://staging.app.ejemplo.tld
  needs:
    - job: build-image
  script:
    - yq -i ".image.tag = \"$CI_COMMIT_SHA\"" apps/app-symfony/values-staging.yaml
    - git add apps/app-symfony/values-staging.yaml
    - git diff --cached --quiet && exit 0
    - git commit -m "staging app-symfony ${CI_COMMIT_SHA}"
    - git push origin HEAD:main
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH

promote-production:
  extends: .promote-gitops
  resource_group: production
  environment:
    name: production
    url: https://app.ejemplo.tld
  needs:
    - job: promote-staging
  script:
    - yq -i ".image.tag = \"$CI_COMMIT_SHA\"" apps/app-symfony/values-production.yaml
    - git add apps/app-symfony/values-production.yaml
    - git diff --cached --quiet && exit 0
    - git commit -m "production app-symfony ${CI_COMMIT_SHA}"
    - git push origin HEAD:main
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
      when: manual
```

Orden en `main`:

```
lint --> phpunit --> sonar --> build-image --> promote-staging --> Argo sync staging
                                                      |
                                                      v
                                            promote-production (manual)
                                                      |
                                                      v
                                            Argo sync production (manual)
```

En un merge request solo corren lint y phpunit.

# 14. Operación diaria

## 14.1 Ver un fallo

1. Pipeline rojo: el log del job (Composer, PHPUnit, Kaniko, `git push`)
2. Pipeline verde y app vieja: mira Argo CD (`OutOfSync`, `Degraded`, ImagePullBackOff, Job PreSync fallido)
3. *Retry* sirve ante fallos de red; no arregla un test rojo ni un values mal escrito

## 14.2 Relanzar un pipeline

**Build → Pipelines → Run pipeline.**

## 14.3 Pipeline programado

Úsalo para `composer audit` o Sonar sin commits. El job necesita `rules` con `$CI_PIPELINE_SOURCE == "schedule"`.

## 14.4 Limpieza

- Caduca artifacts (`expire_in`)
- En el registry, política de retención de tags viejos (conserva los SHA aún desplegados)
- En el runner: limpieza de imágenes no usadas en ventana de mantenimiento

## 14.5 Actualizar GitLab Runner

```sh
sudo apt-get update
sudo apt-get install -y gitlab-runner
sudo gitlab-runner restart
```

# 15. Troubleshooting

## Job stuck: no active runners

Runner offline, tags que no coinciden, o runner de grupo no asignado al proyecto.

## El job no clona el repositorio

DNS / `extra_hosts` / CA interna. Prueba `wget -S -O /dev/null "$CI_SERVER_URL"`.

## `composer install` falla al clonar un paquete privado

Deploy key, job token, `known_hosts` o variable protected en una feature branch.

## PHPUnit no genera Clover

Falta `pcov` o la extensión `pdo_*` que usan los tests.

## Cobertura 0 % en SonarQube

Falta `needs` con artifacts; ruta Clover distinta; scanner sin el XML.

## Kaniko: x509 / 401 / 403 al registry

CA interna no instalada en Kaniko; Container Registry deshabilitado; job sin permiso de push.

## `git push` a gitops: Permission denied

`GITOPS_SSH_KEY` no es File; deploy key sin escritura; `main` de gitops protegida sin permitir esa clave.

## Argo OutOfSync y no sincroniza

Staging: auto-sync desactivado. Producción: sync manual pendiente (esperado). Repo de Argo sin credencial de lectura. Webhook no configurado: espera hasta ~3 min.

## ImagePullBackOff

El tag del values no existe en el registry; falta Secret `gitlab-registry`; el nodo no resuelve `registry.gitlab.ejemplo.tld`.

## PreSync migrate falló

`DATABASE_URL` ausente en el Secret; migración incompatible. El Deployment no debe haber cambiado de tag.

## Pipeline duplicado

Falta `workflow:rules` de la sección 9.5.

## YAML válido, pipeline vacío

Ninguna `rule` coincide con el evento.

# 16. Checklist de puesta en marcha

**Runner**

- [ ] Docker + `gitlab-runner` alineado con GitLab; executor Docker; `privileged = false`
- [ ] Tags `docker,sonar`; job `test-runner` en verde
- [ ] DNS o `extra_hosts` para GitLab, registry y SonarQube

**Proyecto Symfony**

- [ ] Pipeline mínimo en verde
- [ ] `php-cs-fixer` y `phpunit` en verde; Clover descargable
- [ ] `Dockerfile` construye en local

**Variables y protección**

- [ ] `SONAR_HOST_URL` y `SONAR_TOKEN` masked + protected
- [ ] `GITOPS_SSH_KEY` File + protected; deploy key con escritura en `infra/gitops`
- [ ] `main` protegida en app y en gitops; *Pipelines must succeed*

**SonarQube**

- [ ] `sonar-project.properties`; `sonarqube-check` con `needs` de `phpunit`

**GitOps / Argo CD**

- [ ] Container Registry activo; imagen `$CI_COMMIT_SHA` visible tras `main`
- [ ] Chart Helm con `image.tag`; Secrets creados en `staging` y `production`
- [ ] Applications aplicadas; Argo lee `infra/gitops` en solo lectura
- [ ] Staging auto-sync; producción sync manual
- [ ] `promote-staging` actualiza values; Argo queda Synced/Healthy; el Pod corre el SHA
- [ ] `promote-production` manual + protected environment
- [ ] Rollback ensayado en staging (revertir tag en Git)

Sustituye siempre `gitlab.ejemplo.tld`, `sonarqube.ejemplo.tld`, `argocd.ejemplo.tld`, las IPs `10.0.0.*` y `grupo_app` por tus valores reales.
